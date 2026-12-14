"""What the launcher does with an argument, and which technique produced each table — #160.

Three tiers, ADR 0017's:

* **derived** — the classification walks the census and `docs/wayfinder/`, so a new session
  instrument, or a new committed table, fails here on the day it is added rather than the day
  somebody re-reads a list. The `foreign_class` witness is measured against `ij-1.54p.jar`'s own
  entry list, so it cannot drift from the jar either.
* **fixture** — the two new checks against inputs built here, each in **both** directions. This is
  where #147's caution lands: `launcher_drift` returning an empty list is what a broken
  `launcher_drift` also returns, so every check gets an input it must say *yes* to.
* **reference** — the committed `launch-forms.tsv`. Its `parse` arm is re-taken by `--check` in a
  couple of seconds (no JVM at all — the launcher's own `--dry-run`); its `live` arm costs two
  Fijis and is asserted rather than re-taken, the same trade `prefs_isolation.py` makes.

What is deliberately **not** tested: that a launch whose single-instance stub points at a *live*
Fiji has its arguments taken away from it. That is the reading §2 of the findings doc gives for
#149's four failed launches, it is the one explanation the measurement here could not reproduce,
and reproducing it means holding one Fiji open while launching another — which is #61's
measurement that `docs/wayfinder/fiji-locks.md` §8 already declines, for the same reason.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import fiji_locks as fl
import install_drift as idr
import launch_forms as lfm
import session_witness as sw

PY = str(REPO / ".venv" / "Scripts" / "python.exe")


def committed_rows():
    return {(a, f, k): v for a, f, k, v in lfm.read_reference()}


# ---------------------------------------------------------------------------------------
# derived: every session instrument and every table it names, off the repo
# ---------------------------------------------------------------------------------------

def test_every_session_instrument_resolves_to_a_table_or_says_it_commits_none():
    """The walk plus `RENAMED` must reach all 27, and `NO_TABLE` is the only other answer.

    An instrument that commits a table under a name the walk cannot see would otherwise be
    silently unclassified — which is the failure this whole ticket is about, one level up.
    """
    assert sw.structure() == []


def test_no_committed_table_is_unclassified_or_in_conflict():
    """Every table gets a witness of one kind or the other, or a re-take that removes the question."""
    unresolved = [(base, kind) for base, kind, *_ in sw.rows()
                  if kind in ("unclassified", "conflict")]
    assert unresolved == []


def test_the_classification_round_trips_against_the_committed_table():
    assert sw.compare() == []


def test_the_three_kinds_of_witness_all_carry_tables():
    """A kind that classifies nothing is a kind that is not doing any work.

    `technique-free` is the one worth naming: it is six tables, and it is the only kind that
    settles the question by re-measurement rather than by argument.
    """
    kinds: dict[str, int] = {}
    for _, kind, *_ in sw.rows():
        kinds[kind] = kinds.get(kind, 0) + 1
    assert kinds["session-cell"] > 0
    assert kinds["session-source"] > 0
    assert kinds["technique-free"] == len(sw.RETAKEN)
    assert kinds.get("records-both") == len(sw.RECORDS_BOTH)


def test_a_foreign_class_is_one_the_jar_does_not_hold():
    """The `foreign_class` witness, both directions, against the jar's own entry list.

    `ij.IJ` is in the jar and `org.scijava.command.CommandService` is not, so an instrument that
    loads the second could not have run under `jjs -cp ij-1.54p.jar` — the `Java.type` throws
    before the output file is opened, which is #149's own `arguments` lesson in another costume.
    """
    inside = sw.ij_jar_classes()
    assert "ij.IJ" in inside and "ij.Menus" in inside
    assert "org.scijava.command.CommandService" not in inside
    assert sw.foreign_classes('var x = Java.type("org.scijava.command.CommandService");') == \
        ["org.scijava.command.CommandService"]
    assert sw.foreign_classes('var IJ = Java.type("ij.IJ");') == []
    assert sw.foreign_classes('var F = Java.type("java.io.FileWriter");') == []


def test_the_launcher_the_manifest_names_is_the_one_the_census_launches():
    """One launcher, one committed identity — `fiji_locks` and `launch_forms` may not disagree."""
    env = {k: v for k, v in lfm.env_rows()}
    assert env["launcher"] == fl.LAUNCHER.name
    assert idr.launcher_identity(str(fl.FIJI))["launcher_sha256_12"] == env["launcher_sha256_12"]


# ---------------------------------------------------------------------------------------
# fixture: both new checks, in both directions
# ---------------------------------------------------------------------------------------

def test_the_launcher_check_is_quiet_when_the_install_is_the_measured_one():
    assert idr.launcher_drift(str(fl.FIJI)) == []


def test_the_launcher_check_fires_when_the_launcher_is_not_the_measured_one(tmp_path):
    """The positive control. Nothing recorded the launcher before #160, so a swap under 27
    instruments was invisible; a check that cannot say *yes* would leave it that way."""
    manifest = tmp_path / "launch-forms-env.tsv"
    manifest.write_text("key\tvalue\nlauncher\tImageJ-win64.exe\n"
                        "launcher_bytes\t1\nlauncher_sha256_12\tdeadbeefdead\n"
                        "launcher_jar\timagej-launcher-0.0.0.jar\n", encoding="utf-8")
    findings = idr.launcher_drift(str(fl.FIJI), manifest=str(manifest))
    assert len(findings) == 3, findings
    assert any("launcher_sha256_12" in f and "deadbeefdead" in f for f in findings)
    assert any("imagej-launcher-0.0.0.jar" in f for f in findings)


def test_the_launcher_check_says_so_when_there_is_no_manifest_at_all(tmp_path):
    findings = idr.launcher_drift(str(fl.FIJI), manifest=str(tmp_path / "absent.tsv"))
    assert len(findings) == 1 and "launch_forms.py --parse" in findings[0]


def test_a_missing_launcher_reads_as_absent_rather_than_raising(tmp_path):
    assert idr.launcher_identity(str(tmp_path)) == {"launcher": "<absent>"}


def test_the_recorded_form_carries_the_separator_and_the_corrected_one_does_not():
    """The two forms this ticket is about, as argv rather than as prose."""
    recorded = lfm.argv_for("recorded", pathlib.Path("S.js"))
    corrected = lfm.argv_for("corrected", pathlib.Path("S.js"))
    assert recorded[1] == lfm.SEP and lfm.SEP not in corrected
    assert recorded[-2:] == ["--run", "S.js"] == corrected[-2:]
    assert "--allow-multiple" in recorded and "--allow-multiple" in corrected


def test_the_arm_this_run_did_not_measure_is_carried_forward(tmp_path, monkeypatch):
    """`--parse` costs seconds and `--live` costs two Fijis, so each writes without the other. A
    carry-forward that silently dropped the expensive arm would leave a table that still looks
    complete — and `write()` returning early is what an empty `keep_arms` also does, so both
    directions are asserted."""
    monkeypatch.setattr(lfm, "REFERENCE", tmp_path / "launch-forms.tsv")
    monkeypatch.setattr(lfm, "ENV_TSV", tmp_path / "launch-forms-env.tsv")
    live = [("live", "recorded", "ran", "true")]
    parse = [("parse", "recorded", "main_args", "--run x.js")]
    lfm.write(live)
    lfm.write(parse, keep_arms=("live",))
    assert sorted(lfm.read_reference()) == sorted(live + parse)
    lfm.write(parse, keep_arms=())
    assert lfm.read_reference() == parse


def test_compare_names_a_row_the_committed_table_is_missing(tmp_path, monkeypatch):
    """The positive control for `--check`. Against a truncated table it must name what is gone;
    against the real one it says nothing, and "nothing" is what a broken compare also says."""
    monkeypatch.setattr(lfm, "REFERENCE", tmp_path / "launch-forms.tsv")
    monkeypatch.setattr(lfm, "ENV_TSV", tmp_path / "launch-forms-env.tsv")
    lfm.write([("parse", "recorded", "main_args", "--run x.js")])
    findings = lfm.compare()
    assert any("not in the committed table" in f for f in findings), findings
    assert any("no committed reading" in f for f in findings), findings
    assert any("committed '--run x.js'" in f for f in findings), findings


def test_redact_removes_the_three_absolute_paths():
    text = f"{REPO}\\a and {fl.FIJI}/b and {pathlib.Path.home()}/c"
    out = lfm.redact(text)
    assert "<repo>" in out and "<fiji>" in out and "<home>" in out
    assert str(REPO) not in out and str(pathlib.Path.home()) not in out


@pytest.mark.parametrize("cell,bare,source,base,py,expected", [
    (["ij_instance"], [], [], "x.tsv", False, "session-cell"),
    ([], ["null_instance"], [], "x.tsv", False, "bare-cell"),
    ([], [], ["menubar"], "x.tsv", False, "session-source"),
    ([], [], [], "x.tsv", False, "unclassified"),
    (["ij_instance"], ["null_instance"], [], "x.tsv", False, "conflict"),
    (["ij_instance"], ["null_instance"], [], "prefs-isolation.tsv", False, "records-both"),
    ([], [], [], "tiff-reference.tsv", False, "technique-free"),
    # #161's fourth kind: a manifest no JVM wrote...
    ([], [], [], "x-env.tsv", True, "outside-the-jvm"),
    # ...and the three controls that keep it from swallowing a real reading. The third is the one
    # that mattered: `menutree.py` writes its geometry tables from Python and they *are* a session's.
    (["ij_instance"], [], [], "x-env.tsv", True, "session-cell"),
    ([], ["null_instance"], [], "x-env.tsv", True, "bare-cell"),
    ([], [], ["robot"], "menu-geometry.tsv", True, "session-source"),
])
def test_every_branch_of_the_verdict(cell, bare, source, base, py, expected):
    """Including `conflict`, which no committed table reaches — so only a fixture can reach it."""
    assert sw.verdict(base, cell, bare, source, py) == expected


def test_the_re_take_comparison_says_no_to_a_table_that_differs():
    """The positive control for `--retake`. A comparison that agreed with everything would report
    six `identical` lines and zero findings, which is exactly what a correct one reports."""
    assert sw.same_reading("convert-reference.tsv", "a\nb\n", "a\nb\n")
    assert not sw.same_reading("convert-reference.tsv", "a\nb\n", "a\nc\n")
    assert not sw.same_reading("convert-reference.tsv", "a\n", "a\nb\n")


def test_the_re_take_comparison_ignores_the_line_endings_git_owns():
    assert sw.same_reading("convert-reference.tsv", "a\nb\n", "a\r\nb\r\n")


def test_the_re_take_comparison_redacts_only_the_file_that_needs_it():
    """`slice-showinfo.txt` records the private specimen's real path and the committing step
    redacts it; no other table does, and applying the redaction blanket-wide would hide a real
    difference in a path column somewhere else."""
    raw = f"dir={sw.fixture.root()}/x\n"
    assert sw.same_reading("slice-showinfo.txt", raw, "dir=<fixture>/x\n")
    assert not sw.same_reading("convert-reference.tsv", raw, "dir=<fixture>/x\n")


def test_the_re_take_comparison_drops_only_the_rows_the_re_take_cannot_stage():
    """`compr` rows come from a specimen writer the re-take does not run — skipped by prefix for
    that one table, so a `compr` row that changed elsewhere would still be caught."""
    committed = "composite\tbytes\t1\ncompr\tlzw\tx\n"
    assert sw.same_reading("tiff-reference.tsv", "composite\tbytes\t1\n", committed)
    assert not sw.same_reading("convert-reference.tsv", "composite\tbytes\t1\n", committed)


def test_the_structure_ratchet_names_an_instrument_that_resolves_to_nothing(monkeypatch):
    """The positive control for the walk. `structure()` returning `[]` is what a broken walk also
    returns, so it is handed a repo where the two handshake-only instruments are undeclared."""
    monkeypatch.setattr(sw, "NO_TABLE", {})
    findings = sw.structure()
    assert len(findings) == len(
        {"tools/menubar_fiji.js", "tools/menupopup_fiji.js"}), findings
    assert all("names no committed table" in f for f in findings)


def test_the_structure_ratchet_names_a_renamed_table_that_is_not_committed(monkeypatch):
    monkeypatch.setattr(sw, "RENAMED", dict(sw.RENAMED, **{"tools/searchbar.js": ("absent.tsv",)}))
    findings = sw.structure()
    assert any("absent.tsv is not committed" in f for f in findings), findings


def test_a_bare_1_54p_is_not_a_witness_because_ij1_writes_it_into_every_tiff(tmp_path):
    """The trap, pinned. `ImageJ=1.54p` is in the ImageDescription of every TIFF ij1 saves, under
    Fiji as much as under jjs, and the first draft of this classifier called it evidence of a
    `jjs` run — which would have condemned `tiff-descriptions.txt` on a false positive."""
    like_a_tiff_description = "ImageJ=1.54p\nimages=6\nchannels=2\n"
    assert [k for k, (r, _) in sw.BARE.items() if r.search(like_a_tiff_description)] == []
    assert [k for k, (r, _) in sw.CELL.items() if r.search(like_a_tiff_description)] == []
    combined = "env\tIJ.getVersion\t2.14.0/1.54p\n"
    assert "combined_version" in [k for k, (r, _) in sw.CELL.items() if r.search(combined)]


# ---------------------------------------------------------------------------------------
# reference: the committed launch-forms table
# ---------------------------------------------------------------------------------------

def test_every_form_that_names_a_script_produces_one_java_command_line():
    """The measurement that overturns #149's §2: the separator changes nothing.

    Five forms, five spellings, one `net.imagej.Main --run <script>` — so the recorded line and
    the corrected line are the same launch, and the four launches #149 spent were not spent on
    this.
    """
    rows = committed_rows()
    tails = {form: rows[("parse", form, "launcher_tail")]
             for form, tokens in lfm.FORMS if lfm.SCRIPT in tokens}
    assert len(tails) == 5
    assert len(set(tails.values())) == 1, tails
    assert "net.imagej.Main --run" in next(iter(tails.values()))


def test_the_script_reaches_the_main_class_in_every_form():
    rows = committed_rows()
    for form, tokens in lfm.FORMS:
        if lfm.SCRIPT not in tokens:
            continue
        assert rows[("parse", form, "main_args")].startswith("--run "), form


def test_allow_multiple_reaches_the_jvm_in_no_form_at_all():
    """The launcher's own help says it means *do not reuse an existing instance*, and the java
    command line never carries it — which is why `SingleInstanceArgument` still ran in the live
    arm below, in the corrected form as much as the recorded one. The flag is the launcher's, and
    the pid lock is what actually keeps a second run out."""
    rows = committed_rows()
    for form, _ in lfm.FORMS:
        assert rows[("parse", form, "allow_multiple_survives")] == "false", form


def test_the_form_with_no_script_reaches_the_main_class_with_no_arguments():
    """The control: the same launcher, the same everything, minus the one thing under test."""
    rows = committed_rows()
    assert rows[("parse", "no-script", "main_args")] == ""
    assert rows[("parse", "no-script", "launcher_tail")].endswith("net.imagej.Main")


@pytest.mark.parametrize("form", lfm.LIVE_FORMS)
def test_both_live_forms_ran_the_script_in_a_real_fiji(form):
    rows = committed_rows()
    assert rows[("live", form, "ran")] == "true"
    assert rows[("live", form, "ij_instance")] == "true"
    assert rows[("live", form, "timed_out")] == "false"
    assert int(rows[("live", form, "reading_cells")]) == 17


@pytest.mark.parametrize("form", lfm.LIVE_FORMS)
def test_neither_live_form_warned_about_the_argument_149_blamed(form):
    assert committed_rows()[("live", form, "warned_invalid_run")] == "false"


@pytest.mark.parametrize("form", lfm.LIVE_FORMS)
def test_a_stale_stub_is_not_fatal_and_both_forms_ran_past_it(form):
    """Both live launches were taken with a stale stub present — the very condition #149's first
    failure hit — and both printed the connect error and ran the script anyway. So the sentence
    `Could not connect to existing ImageJ instance` is not a launch that failed."""
    rows = committed_rows()
    assert int(rows[("live", form, "stubs_before")]) >= 1
    assert rows[("live", form, "stub_error")] == "true"
    assert rows[("live", form, "ran")] == "true"


def test_the_live_reading_agrees_with_149s_own_launch_row():
    """Cross-instrument: `prefs_isolation.tsv` recorded `repo`/`launch` resolving to the home rung,
    and this ticket's launches were taken from the same working directory. Two instruments, one
    fact, and a disagreement would mean one of them is measuring something else."""
    rows = committed_rows()
    prefs = REPO / "docs" / "wayfinder" / "prefs-isolation.tsv"
    committed = {}
    for line in prefs.read_text(encoding="utf-8").splitlines()[1:]:
        condition, arm, key, value = line.split("\t")
        committed[(condition, arm, key)] = value
    was = committed[("repo", "launch", "prefs_dir")]
    for form in lfm.LIVE_FORMS:
        assert rows[("live", form, "prefs_dir")] == was, form


def test_the_re_taken_tables_still_have_the_digests_the_re_take_reproduced():
    """`--retake` runs three JVMs; this asserts the same six tables for nothing, so a table that
    is edited without re-measuring fails here rather than in a session that has a JVM to spare."""
    assert sw.digests() == [r for r in sw.read_reference() if r[1] == "digest"]


# ---------------------------------------------------------------------------------------
# #162: a launch taken while another Fiji is up
# ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("condition", ["corrected", "no-stub"])
def test_a_launch_beside_another_fiji_keeps_its_own_arguments(condition):
    """The measurement #160 declined and #162 took: nothing is stolen, in either condition."""
    rows = committed_rows()
    assert rows[("held", condition, "ran_here")] == "true"
    assert rows[("held", condition, "ran_there")] == "false"
    assert rows[("held", condition, "reading_from")] == "our run directory"
    assert rows[("held", condition, "timed_out")] == "false"


@pytest.mark.parametrize("condition", ["corrected", "no-stub"])
def test_the_reading_used_our_directory_and_our_preferences(condition):
    """`marker` is the planted value from the *launcher* directory, so the reading is ours: had the
    held Fiji run the script, it would have carried `holder` and its own cwd."""
    rows = committed_rows()
    assert rows[("held", condition, "marker")] == "launcher"
    assert rows[("held", condition, "cwd")].endswith("launcher")
    assert rows[("held", condition, "run_dir_env")] == "true"
    assert rows[("held", condition, "ij_instance")] == "true"


def test_only_a_run_launch_registers_itself_and_an_interactive_fiji_never_does():
    """The pivot, and the second condition is what makes it evidence rather than coincidence.

    With every stub shelved the name was free for 75 s: the interactive holder still wrote none, and
    the `--run` launch wrote one. So the population that can be the other end of the handoff is
    exactly the population the pid lock serialises.
    """
    rows = committed_rows()
    assert rows[("held", "corrected", "stubs_from_holder")] == "0"
    assert rows[("held", "no-stub", "stubs_from_holder")] == "0"
    assert rows[("held", "no-stub", "stubs_moved_aside")] == "1"
    assert rows[("held", "no-stub", "stubs_from_launch")] == "1"


def test_the_connect_error_names_a_stale_file_and_not_a_rival_process():
    """A Fiji was up in both conditions and only the one with a leftover stub printed it. So the
    sentence #149 read as *another Fiji is interfering* has never meant that."""
    rows = committed_rows()
    assert rows[("held", "corrected", "stub_error")] == "true"
    assert rows[("held", "no-stub", "stub_error")] == "false"


def test_a_running_fiji_is_noted_rather_than_refused():
    """The decision. `other_fiji()` is a note whose text names the mechanism and the measurement —
    not a refusal, because refusing would block a legitimate launch on a `tasklist` reading."""
    said = fl.other_fiji()
    assert said == [] or (len(said) == 1 and "registers no single-instance stub" in said[0])
    # And the shape of the note is asserted whether or not a Fiji happens to be up right now.
    source = (REPO / "tools" / "fiji_locks.py").read_text(encoding="utf-8")
    assert "another Fiji is already running" in source
    assert "argument-theft.md" in source


def test_the_note_fires_exactly_when_a_fiji_is_running(monkeypatch):
    """Both directions, since the live answer depends on what is on the desktop right now."""
    monkeypatch.setattr(fl, "_imagej_running", lambda: True)
    assert len(fl.other_fiji()) == 1
    monkeypatch.setattr(fl, "_imagej_running", lambda: False)
    assert fl.other_fiji() == []


def test_the_held_arm_plants_a_different_marker_in_each_directory():
    """The whole provenance discriminator, and it is one line of a preferences file."""
    assert "launcher" in lfm.planted("launcher")
    assert "holder" in lfm.planted("holder")
    assert lfm.planted("holder") != lfm.planted("launcher")
    # `prefs_isolation.js:143` reads this key; a rename there would silently stop the arm working.
    probe = (REPO / "tools" / "prefs_isolation.js").read_text(encoding="utf-8")
    assert 'Prefs.get("pyfiji.probe149"' in probe
    assert ".pyfiji.probe149=" in lfm.planted("x")


def test_shelving_the_stubs_refuses_to_run_while_a_fiji_is_alive(monkeypatch):
    """#149's ruling, kept: a stub holds a host and a port rather than a pid, so it may only be
    touched when nothing could own it. The check is the precondition, not a comment."""
    monkeypatch.setattr(fl, "_imagej_running", lambda: True)
    with pytest.raises(SystemExit, match="provably stale"):
        with lfm.without_stubs():
            pass


def test_the_stub_shelf_restores_and_never_raises(tmp_path, monkeypatch):
    """The positive control for the cleanup that ate a reading. Both endings: a free name is
    restored, and a name re-occupied while shelved is reported rather than thrown."""
    monkeypatch.setattr(fl, "_imagej_running", lambda: False)
    monkeypatch.setattr(fl, "STUBS", tmp_path)
    stub = tmp_path / "ImageJ-someone-1.stub"
    stub.write_bytes(b"proxy")
    with lfm.without_stubs() as aside:
        assert aside == ["ImageJ-someone-1.stub"]
        assert not stub.exists(), "the stub should be out of the way inside the block"
    assert stub.read_bytes() == b"proxy", "and back afterwards"

    # Re-occupied while shelved, by a read-only file — the exact case whose restore threw.
    import os
    import stat as stat_mod
    with lfm.without_stubs():
        stub.write_bytes(b"fresh")
        os.chmod(stub, stat_mod.S_IREAD)
    assert stub.exists(), "the newer stub stays; the cleanup must not raise"
    assert stub.read_bytes() == b"fresh", "and the newer one wins — it is the live registration"
    assert not list(tmp_path.glob("*.aside-162")), "the shelved copy is dropped, not left as litter"
    os.chmod(stub, stat_mod.S_IWRITE)


def test_the_reading_is_read_from_our_run_directory_first(tmp_path):
    """The arm's whole discriminator, with a control for each way it could lie.

    Reading the fallback first would report a leftover from an earlier run as though this launch had
    been robbed — so the order is asserted by handing it *both* files with different contents.
    """
    here, fallback = tmp_path / "here.tsv", tmp_path / "there.tsv"
    here.write_text("marker\tlauncher\n", encoding="utf-8")
    fallback.write_text("marker\tholder\n", encoding="utf-8")
    rows, whose = lfm.read_reading(here, fallback)
    assert (rows["marker"], whose) == ("launcher", "our run directory")

    here.unlink()
    rows, whose = lfm.read_reading(here, fallback)
    assert (rows["marker"], whose) == ("holder", "the no-run-dir fallback")

    fallback.unlink()
    assert lfm.read_reading(here, fallback) == ({}, "<none>")


def test_the_re_take_still_reproduces_every_technique_free_table():
    """Three JVMs, ~13 s, and it is the assertion the whole `technique-free` verdict rests on.

    The digest test above pins the committed bytes; only this one says the *instrument* still
    produces them under `jjs`. Without it, `technique-free` would be a claim about a measurement
    taken once and never repeated — which is the shape of the finding this ticket had to correct.
    """
    done = subprocess.run([PY, str(REPO / "tools" / "session_witness.py"), "--retake"],
                          cwd=str(REPO), capture_output=True, text=True, timeout=1800)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.count("identical under jjs") == len(sw.RETAKEN), done.stdout


def test_the_parse_arm_re_takes_clean():
    """The whole `parse` arm, re-measured against the committed table — six launcher processes,
    no JVM, a couple of seconds."""
    done = subprocess.run([PY, str(REPO / "tools" / "launch_forms.py"), "--check", "--live-parse"],
                          cwd=str(REPO), capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "DECLINED" not in done.stdout, "--live-parse must restore the comparison it declines"


def _no_process(*args, **kwargs):
    raise AssertionError(f"an offline --check started a process: {args[:1]}")


@pytest.fixture
def offline(monkeypatch):
    """`--check` with no live opt-in, and every way of starting the launcher made to fail loudly."""
    monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    monkeypatch.setattr(lfm.subprocess, "run", _no_process)
    monkeypatch.setattr(lfm.subprocess, "Popen", _no_process)
    monkeypatch.setattr(lfm, "parse", _no_process)
    return monkeypatch


def test_the_bare_check_declines_the_parse_arm_without_starting_the_launcher(offline, capsys):
    """An unattended sweep runs `--check` and must never reach `ImageJ-win64.exe`. What it can do
    offline it does -- the committed table's shape -- and it says out loud what it did not."""
    assert lfm.main(["--check"]) == 0
    out = capsys.readouterr().out
    assert "DECLINED parse: not run -- pass --live-parse or set PYFIJI_LIVE_FIJI=1" in out
    assert f"{len(lfm.FORMS)} forms, 0 findings" in out
    assert "parse" in dict(entry.split(":", 1) for entry in lfm.DECLINES)


def _committed_lines():
    return lfm.REFERENCE.read_text(encoding="utf-8").splitlines()


def _drop(prefix):
    return lambda lines: [line for line in lines if not line.startswith(prefix)]


@pytest.mark.parametrize("damage, expect", [
    (_drop("parse\tno-flag\tmain_args\t"), "parse/no-flag/main_args: not in the committed table"),
    (_drop("parse\trecorded\t"), "parse/recorded/launcher_tail: not in the committed table"),
    (_drop("live\tcorrected\tran\t"), "live/corrected: no committed reading"),
    (lambda lines: [*lines, "parse\tcorrected\tmain_args"], "malformed row"),
    (lambda lines: lines[:1], "no committed rows"),
], ids=["missing-cell", "missing-form", "missing-live-ran", "corrupt-row", "header-only"])
def test_the_bare_check_still_fails_on_a_damaged_committed_table(
        offline, tmp_path, capsys, damage, expect):
    """Declining the re-take is not declining the table: a missing or corrupt committed row is
    still a red, and still without a launcher process."""
    ref = tmp_path / "launch-forms.tsv"
    ref.write_text("\n".join(damage(_committed_lines())) + "\n", encoding="utf-8")
    offline.setattr(lfm, "REFERENCE", ref)
    assert lfm.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert expect in out
    assert "DECLINED parse" in out


def test_the_bare_check_fails_when_the_committed_table_is_missing(offline, tmp_path, capsys):
    offline.setattr(lfm, "REFERENCE", tmp_path / "absent.tsv")
    assert lfm.main(["--check"]) == 1
    assert "no committed rows" in capsys.readouterr().out


@pytest.mark.parametrize("argv, env", [
    (["--check", "--live-parse"], None),
    (["--check"], "1"),
], ids=["flag", "env"])
def test_the_live_opt_in_runs_the_re_take_and_declines_nothing(monkeypatch, capsys, argv, env):
    """Both restorers the decline names reach `compare()` -- the re-take itself is stubbed, since
    what is under test is the gate, and the real re-take is `test_the_parse_arm_re_takes_clean`."""
    if env is None:
        monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    else:
        monkeypatch.setenv("PYFIJI_LIVE_FIJI", env)
    called = []
    monkeypatch.setattr(lfm, "compare", lambda: called.append(True) or [])
    monkeypatch.setattr(lfm, "reference_findings", _no_process)
    assert lfm.main(argv) == 0
    assert called == [True]
    assert "DECLINED" not in capsys.readouterr().out
