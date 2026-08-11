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

import fiji_locks as fl                                                        # noqa: E402
import install_drift as idr                                                    # noqa: E402
import launch_forms as lfm                                                     # noqa: E402
import session_witness as sw                                                   # noqa: E402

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
    done = subprocess.run([PY, str(REPO / "tools" / "launch_forms.py"), "--check"],
                          cwd=str(REPO), capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stdout + done.stderr
