"""The fifth door, held to being two queries that disagree rather than one reading.

[#176](https://github.com/aseeber/PyFiji/issues/176) asked what `Cache Sample Images ` closes on and
**how many other rows write where nobody watches**. `tools/outside_jvm.py` had declared the door
ungreppable because every writer in ij1 greps alike; the answer is that the *destination's*
expression does not, and that the JVM will name the destination outright if you ask it with the
right hook. So there are two queries, and this module holds each of them to being a derivation.

SEVEN TIERS
===========
1. **The ruling.** The static conjunction finds the standing instance; the runtime oracle finds a
   row the conjunction cannot see; the disagreement is pinned in both directions so a third is a
   finding.
2. **The static half is derived, not listed.** Candidates are `command-effects.tsv`'s `klass`
   column meeting `CONJUNCTION`, the narrowing is a predicate on `arg`, and both kept false
   positives are named with an arm that says `no`.
3. **The runtime half is attributable.** `events == inside_w + outside_w` per row, the census
   covers the reference row for row, and nothing was written on the thread `runCommand` blocks.
4. **The redaction is tighter here than `path()` is, on purpose.** A bucket whose leaves belong to
   this person spells none of them, and a planted leaf turns `--check` red.
5. **The row's own answer.** The cache is idempotent across the drive, the write count equals
   `getSampleImageNames()`'s length, and `samples/` is absent from both of Fiji's manifests.
6. **The transparency control.** A `SecurityManager` would make AWT draw a warning banner if the
   permission were denied, and a banner moves every geometry reference in this repo. The two
   readings of ij1's own window either side of the install must be identical.
7. **The instrument's hygiene.** The flag is validated rather than defaulted, the table's name is a
   literal so `session_witness.py` can attribute it, the recorder is a real Java class rather than
   a Nashorn adapter, and the manager is removed before the halt.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import outside_jvm as oj
import write_census as wc

REPO = pathlib.Path(__file__).resolve().parent.parent
HARNESS = REPO / "tools" / "command_effects.js"

#: The counts #176 measured, spelled here as well as in the module: a ratchet the suite cannot see
#: is a ratchet the suite does not hold, and these are the figures the findings doc quotes.
CONJUNCTION_CLASSES = 14
CANDIDATES = 45
CROSSES = 2
CROSSES_LIVE = 1
POPULATION = ("AVI... ", "Cache Sample Images ", "Copy to System", "Measure...")
WROTE_BYTES = ("AVI... ", "Cache Sample Images ", "Copy to System")


@pytest.fixture(scope="module")
def rows():
    return wc.census()


@pytest.fixture(scope="module")
def js():
    return open(HARNESS, encoding="utf-8").read()


# --------------------------------------------------------------- 1. the ruling
def test_check_is_green():
    assert wc.findings() == []


def test_the_static_conjunction_finds_the_standing_instance():
    """The row `outside_jvm.FIFTH_DOOR` names as unfindable is the one the conjunction finds."""
    live = [r["label"] for r in wc.crosses() if not wc.excluded(r)]
    assert live == [oj.FIFTH_DOOR]


def test_the_two_halves_disagree_in_both_directions():
    static_live = {r["label"] for r in wc.crosses() if not wc.excluded(r)}
    runtime_live = {r["label"] for r in wc.outside() if wc.wrote_bytes(r)}
    assert runtime_live - static_live == set(wc.RUNTIME_ONLY)
    assert static_live - runtime_live == set(wc.STATIC_ONLY)
    # and the disagreement is not vacuous: the two sets are not equal
    assert static_live != runtime_live


def test_the_runtime_only_row_is_not_ij1s_to_grep():
    """`AVI_Writer` writes through `javax.imageio`, so no depth of scan over `ij/` finds it."""
    rows = {r["label"]: r for r in wc.census()}
    assert len(wc.RUNTIME_ONLY) == 2
    for label in wc.RUNTIME_ONLY:
        row = rows[label]
        assert row["klass"] not in wc.CONJUNCTION, label
        # both reach java.io.tmpdir through javax.imageio, which is not ij1's to grep
        assert wc.buckets_of(row) == ("<temp>",), label
        assert wc.wrote_bytes(row), label


def test_the_population_is_pinned_by_name_not_counted():
    assert tuple(sorted(r["label"] for r in wc.outside())) == tuple(sorted(POPULATION))
    assert tuple(sorted(wc.POPULATION)) == tuple(sorted(POPULATION))


# --------------------------------------------------- 2. the static half is derived
def test_candidates_come_from_the_reference_and_the_conjunction():
    assert len(wc.CONJUNCTION) == CONJUNCTION_CLASSES
    assert len(wc.candidates()) == CANDIDATES == wc.CANDIDATES
    for r in wc.candidates():
        assert r["klass"] in wc.CONJUNCTION
    assert len(wc.crosses()) == CROSSES == wc.CROSSES


def test_a_conjunction_class_entering_the_row_set_with_no_arm_goes_red(monkeypatch):
    """A class the scan finds and nobody ruled on must be a failure, not a silent `no`."""
    real = dict(wc.ARMS)
    monkeypatch.setitem(wc.CONJUNCTION, "ij.plugin.Clipboard",
                        {"writers": {"stream": (1,)}, "dests": {"prefs": (2,)}})
    monkeypatch.setattr(wc, "ARMS", real)
    bad = [b for b in wc.findings() if b.startswith("unruled:")]
    assert bad, "a new conjunction class with no arm ruling must be reported"


def test_an_arm_ruling_for_a_class_that_backs_nothing_goes_red(monkeypatch):
    monkeypatch.setitem(wc.ARMS, "ij.plugin.NoSuchThing",
                        wc.Arm(lambda a: False, "cite", "why"))
    bad = [b for b in wc.findings() if b.startswith("spare:")]
    assert bad


@pytest.mark.parametrize("klass,site", [
    ("ij.plugin.Compiler", "StringWriter"),
    ("ij.plugin.AVI_Reader", '"r"'),
])
def test_the_two_kept_false_positives_are_named_in_their_own_ruling(klass, site):
    """A scan narrowed until its false positives vanished would be narrowed by the answer."""
    arm = wc.ARMS[klass]
    assert site in arm.why or site in arm.citation
    rows = [r for r in wc.candidates() if r["klass"] == klass]
    assert rows and all(arm.reaches(r["arg"]) == "no" for r in rows)


def test_the_scan_regexes_require_a_literal_key():
    """The fifteenth `getDirectory` case is a DirectoryChooser, which is the user naming a place."""
    rx = re.compile(wc.DESTINATIONS["getDirectory"])
    assert rx.search('IJ.getDirectory("imagej")')
    assert rx.search('IJ.getDir("downloads")')
    assert not rx.search("IJ.getDirectory(title)")
    assert not rx.search('IJ.getDirectory("Choose a folder")')


def test_dir_keys_are_ij1s_own_fourteen():
    """Every key the module names must appear in `IJ.getDirectory`'s switch, and none be invented."""
    src = open(REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "IJ.java",
                  encoding="utf-8").read()
    for key in wc.DIR_KEYS:
        assert f'"{key}"' in src, key
    assert len(set(wc.DIR_KEYS)) == 14


# ----------------------------------------------- 3. the runtime half is attributable
def test_the_census_covers_the_reference_row_for_row(rows):
    ref = {r["label"] for r in wc.effects()}
    mine = {r["label"] for r in rows}
    # The reference's own 424 rows are 422 labels plus the two controls, so the census covers it
    # exactly rather than with a surplus -- which is why `findings()` allows the controls either way.
    assert ref == mine
    assert {"<no command>", "<unrecognised command>"} <= mine


def test_every_rows_arithmetic_holds(rows):
    for r in rows:
        assert int(r["events"]) == int(r["inside_w"]) + int(r["outside_w"]), r["label"]


def test_nothing_was_written_on_the_thread_runcommand_blocks(rows):
    for r in rows:
        names = [t for t in r["threads"].split(",") if t not in ("", "-")]
        assert wc.FORBIDDEN_THREAD not in names, r["label"]


def test_the_command_thread_is_the_one_the_harness_names(rows, js):
    """The attribution is only as good as the thread name, so the two must be the same string."""
    assert 'new Thread(body, "Run$_cef")' in js
    seen = {t for r in rows for t in r["threads"].split(",") if t not in ("", "-")}
    assert "Run$_cef" in seen


def test_both_controls_wrote_nothing(rows):
    """The precondition's own footprint, measured rather than subtracted by argument."""
    controls = [r for r in rows if r["outcome"] == "CONTROL"]
    assert len(controls) == 2
    for r in controls:
        assert int(r["events"]) == 0, r["label"]


def test_the_recorder_and_the_files_key_agree_about_W(rows):
    """Two independent instruments on one door: the `files` digest and `checkWrite`.

    A row that wrote inside `W` must be a row whose `files` field the reference records as having
    moved. They are measured by different mechanisms in different runs, so agreement is evidence
    the oracle is complete for the door the reference could already see.
    """
    half = {r["label"]: r for r in
            wc._read_tsv(wc.WAYFINDER / "command-effects.a.tsv")}
    checked, gates = 0, []
    for r in rows:
        if int(r["inside_w"]) == 0 or r["outcome"] == "CONTROL":
            continue
        moved = half[r["label"]]["changed"].split(",")
        if r["label"] in wc.ASKED_ONLY:
            # The one row whose events are GATES rather than writes, and the `files` key agrees
            # with that reading from a third direction: it did not move. `via` is tallied for
            # outside-W events only, so this is the only evidence available for an inside-W gate.
            assert "files" not in moved, f"{r['label']!r} is asked-only and files moved anyway"
            gates.append(r["label"])
            continue
        assert "files" in moved, f"{r['label']!r} wrote in W, the files key did not move"
        checked += 1
    assert checked >= 15, f"only {checked} rows wrote inside W; the cross-check is vacuous"
    assert gates == list(wc.ASKED_ONLY)


# ------------------------------------------------------------ 4. the redaction
def test_a_bucket_whose_leaves_are_this_persons_spells_none_of_them(rows):
    for r in rows:
        for bucket, names in wc.leaves_of(r).items():
            if bucket in wc.UNNAMED_BUCKETS:
                assert names == "", (r["label"], bucket, names)


def test_a_planted_home_leaf_goes_red(monkeypatch):
    real = wc.census()
    poisoned = [dict(r) for r in real]
    poisoned[-1]["destinations"] = "<home>=1:private.tif"
    poisoned[-1]["outside_w"] = "1"
    poisoned[-1]["events"] = str(int(poisoned[-1]["inside_w"]) + 1)
    monkeypatch.setattr(wc, "census", lambda: poisoned)
    bad = [b for b in wc.findings() if b.startswith("redaction:")]
    assert bad


def test_the_bucket_vocabulary_is_closed_and_disjoint():
    assert not set(wc.NAMED_BUCKETS) & set(wc.UNNAMED_BUCKETS)
    used = {b for r in wc.census() for b in wc.buckets_of(r)}
    assert used <= set(wc.NAMED_BUCKETS) | set(wc.UNNAMED_BUCKETS)


def test_an_unknown_bucket_goes_red(monkeypatch):
    poisoned = [dict(r) for r in wc.census()]
    poisoned[-1]["destinations"] = "<somewhere>=1"
    poisoned[-1]["outside_w"] = "1"
    poisoned[-1]["events"] = str(int(poisoned[-1]["inside_w"]) + 1)
    monkeypatch.setattr(wc, "census", lambda: poisoned)
    bad = [b for b in wc.findings() if b.startswith("vocabulary:")]
    assert bad


# ------------------------------------------------------- 5. the row's own answer
def test_the_cache_is_idempotent_across_the_drive():
    ok, moved = wc.samples_idempotent()
    assert ok, moved


def test_three_snapshots_and_the_write_count_is_the_list_length():
    snaps = {r["when"]: r for r in wc.samples()}
    assert set(snaps) == {"before", "after", "end"}
    listed = [x for x in snaps["after"]["listed"].split(";") if x]
    cache = wc.samples_files(snaps["after"])
    assert len(listed) == len(cache)
    row = {r["label"]: r for r in wc.census()}[oj.FIFTH_DOOR]
    assert int(row["outside_w"]) == len(cache)


def test_a_moved_cache_file_is_named_not_counted(monkeypatch):
    real = wc.samples()
    poisoned = [dict(r) for r in real]
    for r in poisoned:
        if r["when"] == "after":
            first = r["cache"].split(";")[0]
            name, _rest = first.split(":", 1)
            r["cache"] = r["cache"].replace(first, f"{name}:0:deadbeef", 1)
    monkeypatch.setattr(wc, "samples", lambda: poisoned)
    ok, moved = wc.samples_idempotent()
    assert not ok
    assert moved and ":" in moved[0] and "->" in moved[0]


def test_the_destination_is_in_neither_of_fijis_manifests():
    """Why the row may be driven at all: `samples/` is not something the install tracks."""
    ij = pathlib.Path("C:/Utility/Fiji.app")
    if not ij.exists():
        pytest.skip("the fidelity target is not on this box")
    checks, db = wc.manifests(ij)
    assert checks["samples"] == wc.CHECKSUMS_SAMPLES_ENTRIES == 0
    assert db["samples"] == wc.DB_XML_SAMPLES == 0
    # The clause that proves the field was found: the first draft read the wrong column and
    # reported zero under `jars/` as well, which is a zero that agrees with the answer for the
    # wrong reason.
    assert checks["jars"] == wc.CHECKSUMS_JARS_ENTRIES > 0
    assert db["entries"] >= 9000, "a manifest this small was not read"


# ---------------------------------------------------- 6. the transparency control
def test_the_manager_moved_no_geometry():
    e = wc.envs()
    before, after = e[wc.CONTROL_BEFORE], e[wc.CONTROL_AFTER]
    assert after.startswith(before)
    assert "warningString=null" in before


def test_a_banner_would_go_red(monkeypatch):
    e = dict(wc.envs())
    e[wc.CONTROL_AFTER] = e[wc.CONTROL_AFTER].replace("warningString=null",
                                                      "warningString=Java Applet Window")
    monkeypatch.setattr(wc, "envs", lambda: e)
    bad = [b for b in wc.findings() if b.startswith("control:")]
    assert bad


def test_the_env_table_carries_every_row_the_census_owns():
    e = wc.envs()
    for k in wc.ENV_ROWS:
        assert k in e, k
    assert e["PYFIJI_CEF_WRITES"].startswith("1")


# ------------------------------------------------------- 7. the instrument's hygiene
def test_the_flag_is_validated_rather_than_defaulted(js):
    assert 'System.getenv("PYFIJI_CEF_WRITES")' in js
    assert "it must be '0' or '1'" in js


def test_the_recorder_is_a_real_java_class_not_a_nashorn_adapter(js):
    """`Java.extend(SecurityManager)` puts a JS call on every permission check the JVM makes."""
    assert "javassist.ClassPool" in js
    assert "PyFijiWriteRecorder" in js
    # The forbidden form appears in the header that documents why it is forbidden -- #175's
    # MN_GETHMENU trap exactly -- so the search is over code lines, and the documentation is
    # asserted to be there rather than merely tolerated.
    code = [ln for ln in js.split(chr(10))
            if not ln.lstrip().startswith("//") and not ln.lstrip().startswith("#:")]
    for line in code:
        assert "Java.extend" not in line or "SecurityManager" not in line, line
    assert "Java.extend(java.lang.SecurityManager)" in js, "the trap must stay documented"


def test_the_manager_permits_everything_and_records_only_two_checks(js):
    """A manager that denied anything would be measuring its own policy, not the row."""
    assert "public void checkPermission(java.security.Permission p) { }" in js
    assert "public void checkPermission(java.security.Permission p, Object c) { }" in js
    assert "public void checkRead(String f) { }" in js
    for hook in ("checkWrite", "checkDelete"):
        assert f"public void {hook}(String f) {{ if (armed)" in js


def test_the_manager_is_removed_before_the_halt(js):
    removal = js.index("System.setSecurityManager(null)")
    halt = js.rindex("Runtime.getRuntime().halt(")
    assert removal < halt


@pytest.mark.parametrize("name", ["write-census.tsv", "samples-cache.tsv"])
def test_the_table_names_are_literals_the_witness_can_attribute(name, js):
    assert f'"/{name}"' in js


def test_the_census_is_not_written_when_the_flag_is_off(js):
    """With the variable unset the harness must behave exactly as it did, so every write of the
    census sits behind the flag rather than behind a truthiness test on the string."""
    assert "if (WRITES) {" in js
    assert "if (!WRITES || writesw === null) return;" in js
    assert "if (!WRITES || samplesw === null) return;" in js
    assert "if (!WRITES || RECARMED === null) return;" in js


def test_the_census_says_it_is_not_resumable(js):
    """`TSV` is opened in append and this one in truncate, so a resumed launch would be partial."""
    assert "NOT RESUMABLE" in js


def test_the_module_states_what_it_cannot_see():
    for phrase in ("native code", "sometimes", "child process"):
        assert phrase in wc.__doc__


def test_the_install_agrees_with_a_table_fetched_three_weeks_before_this_ticket():
    """The fourth reading of the row's idempotence, and it was behind a flag nobody passed.

    `samples_survey.py`'s digest table was fetched from `imagej.net` on 2026-07-29 and its header
    already records it as corroborated against what the row left in this install on 2026-07-28. Its
    `--fiji-dir` cross-check compares that table with the install's own `samples/` and had never
    been run: its unflagged output says so in as many words.
    """
    ij = pathlib.Path("C:/Utility/Fiji.app")
    if not ij.exists():
        pytest.skip("the fidelity target is not on this box")
    import samples_survey as ss
    digests = {r["file"]: r for r in wc._read_tsv(ss.DIGESTS)}
    snaps = {r["when"]: r for r in wc.samples()}
    cache = wc.samples_files(snaps["after"])
    assert len(digests) == len(cache) == 36
    for name, cell in cache.items():
        length, _, short = cell.partition(":")
        row = digests.get(name)
        assert row is not None, name
        assert int(row["bytes"]) == int(length), name
        assert row["sha256"].startswith(short), (name, row["sha256"], short)


# ------------------------------------------- 8. every clause of findings() can be told apart
def _tags(bad):
    return {b.split(":", 1)[0] for b in bad}


def _plant_rows(monkeypatch, edit):
    """Run `findings()` over a deep copy of the census that `edit` has been let loose on."""
    poisoned = [dict(r) for r in wc.census()]
    edit(poisoned)
    monkeypatch.setattr(wc, "census", lambda: poisoned)
    return _tags(wc.findings())


def _quiet_row(rows):
    return next(r for r in rows if int(r["outside_w"] or 0) == 0 and r["outcome"] != "CONTROL")


def _loud_row(rows):
    return next(r for r in rows if r["label"] == "Cache Sample Images ")


def test_a_census_missing_a_reference_row_goes_red(monkeypatch):
    def edit(rows):
        rows.remove(_quiet_row(rows))
    assert "coverage" in _plant_rows(monkeypatch, edit)


def test_a_census_row_the_reference_lacks_goes_red(monkeypatch):
    def edit(rows):
        rows.append(dict(_quiet_row(rows), label="No Such Command..."))
    assert "extra" in _plant_rows(monkeypatch, edit)


def test_a_census_missing_a_control_goes_red(monkeypatch):
    def edit(rows):
        rows[:] = [r for r in rows if r["label"] != "<no command>"]
    assert "controls" in _plant_rows(monkeypatch, edit)


def test_events_not_equal_to_inside_plus_outside_goes_red(monkeypatch):
    def edit(rows):
        r = _quiet_row(rows)
        r["events"] = str(int(r["events"] or 0) + 1)
    assert "arithmetic" in _plant_rows(monkeypatch, edit)


def test_an_outside_write_with_no_destination_goes_red(monkeypatch):
    def edit(rows):
        _loud_row(rows)["destinations"] = "-"
    assert "silent" in _plant_rows(monkeypatch, edit)


def test_a_destination_with_no_outside_write_goes_red(monkeypatch):
    def edit(rows):
        _quiet_row(rows)["destinations"] = "<tmp>=1"
    assert "phantom" in _plant_rows(monkeypatch, edit)


def test_outside_writes_with_the_wrong_number_of_vias_goes_red(monkeypatch):
    def edit(rows):
        _quiet_row(rows)["via"] = "java.io.File=1"
    assert "via-arithmetic" in _plant_rows(monkeypatch, edit)


def test_relative_over_events_goes_red(monkeypatch):
    def edit(rows):
        r = _quiet_row(rows)
        r["relative"] = str(int(r["events"] or 0) + 1)
    assert "relative" in _plant_rows(monkeypatch, edit)


def test_a_pinned_row_with_no_census_row_goes_red(monkeypatch):
    def edit(rows):
        rows[:] = [r for r in rows if r["label"] != "Measure..."]
    assert "buckets" in _plant_rows(monkeypatch, edit)


def test_a_pinned_row_that_reached_another_bucket_goes_red(monkeypatch):
    def edit(rows):
        r = next(r for r in rows if r["label"] == "Measure...")
        r["destinations"] = "<tmp>=" + r["destinations"].split("=", 1)[1]
    assert "buckets" in _plant_rows(monkeypatch, edit)


def test_a_repinned_wrote_bytes_goes_red(monkeypatch):
    monkeypatch.setattr(wc, "WROTE_BYTES", ("AVI... ",))
    assert "wrote-bytes" in _tags(wc.findings())


def test_a_via_outside_both_vocabularies_goes_red(monkeypatch):
    def edit(rows):
        r = _loud_row(rows)
        r["via"] = "bogus.Writer=" + r["outside_w"]
    assert "via-vocabulary" in _plant_rows(monkeypatch, edit)


def test_a_repinned_static_only_goes_red(monkeypatch):
    monkeypatch.setattr(wc, "STATIC_ONLY", ("Phantom...",))
    assert "static-only" in _tags(wc.findings())


def test_a_repinned_runtime_only_goes_red(monkeypatch):
    monkeypatch.setattr(wc, "RUNTIME_ONLY", ())
    assert "runtime-only" in _tags(wc.findings())


def test_a_repinned_crosses_goes_red(monkeypatch):
    monkeypatch.setattr(wc, "CROSSES", wc.CROSSES + 1)
    assert "crosses" in _tags(wc.findings())


def test_a_repinned_crosses_live_goes_red(monkeypatch):
    monkeypatch.setattr(wc, "CROSSES_LIVE", wc.CROSSES_LIVE + 1)
    assert "crosses-live" in _tags(wc.findings())


def test_a_write_on_the_forbidden_thread_goes_red(monkeypatch):
    def edit(rows):
        _loud_row(rows)["threads"] = wc.FORBIDDEN_THREAD
    assert "attribution" in _plant_rows(monkeypatch, edit)


def test_a_missing_snapshot_goes_red(monkeypatch):
    kept = [dict(r) for r in wc.samples() if r["when"] != "end"]
    monkeypatch.setattr(wc, "samples", lambda: kept)
    assert "snapshots" in _tags(wc.findings())


def test_a_moved_cache_file_goes_red_in_findings(monkeypatch):
    poisoned = [dict(r) for r in wc.samples()]
    for r in poisoned:
        if r["when"] == "after":
            first = r["cache"].split(";")[0]
            name, _rest = first.split(":", 1)
            r["cache"] = r["cache"].replace(first, f"{name}:0:deadbeef", 1)
    monkeypatch.setattr(wc, "samples", lambda: poisoned)
    assert "idempotence" in _tags(wc.findings())


def test_a_listed_name_the_cache_does_not_hold_goes_red(monkeypatch):
    poisoned = [dict(r) for r in wc.samples()]
    for r in poisoned:
        if r["when"] == "after":
            r["listed"] = r["listed"] + ";extra.tif"
    monkeypatch.setattr(wc, "samples", lambda: poisoned)
    assert "listed" in _tags(wc.findings())


def test_a_write_count_that_is_not_the_cache_size_goes_red(monkeypatch):
    def edit(rows):
        r = _loud_row(rows)
        r["outside_w"] = str(int(r["outside_w"]) + 1)
        r["events"] = str(int(r["events"]) + 1)
    assert "writes" in _plant_rows(monkeypatch, edit)


def test_an_env_table_missing_a_row_goes_red(monkeypatch):
    e = {k: v for k, v in wc.envs().items() if k != "the recorder"}
    monkeypatch.setattr(wc, "envs", lambda: e)
    assert "env" in _tags(wc.findings())


def test_a_control_row_without_warning_null_goes_red(monkeypatch):
    e = dict(wc.envs())
    e[wc.CONTROL_BEFORE] = e[wc.CONTROL_BEFORE].replace("warningString=null", "warningString=x")
    e[wc.CONTROL_AFTER] = e[wc.CONTROL_BEFORE]
    monkeypatch.setattr(wc, "envs", lambda: e)
    assert "control-warning" in _tags(wc.findings())


def test_a_changed_null_key_list_goes_red(monkeypatch):
    e = dict(wc.envs())
    e[wc.NULL_KEYS_ROW] = "image,file"
    monkeypatch.setattr(wc, "envs", lambda: e)
    assert "null-keys" in _tags(wc.findings())


def test_a_missing_asset_goes_red(monkeypatch):
    monkeypatch.setattr(wc, "DIGESTS", {"no-such-table.tsv": "ab" * 32})
    assert "missing" in _tags(wc.findings())


def test_a_mismatched_digest_goes_red(monkeypatch):
    monkeypatch.setattr(wc, "DIGESTS", {"write-census.tsv": "0" * 64})
    assert "digest" in _tags(wc.findings())
