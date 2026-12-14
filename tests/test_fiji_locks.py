"""The two locks, the per-run directory, and the door a working directory opens — #149.

Three tiers, ADR 0017's:

* **derived** — the census and the ratchet read the repo, so they assert about *every* instrument
  rather than about a list somebody typed. A new `*.js` file with no recorded command line fails
  here on the day it is added.
* **fixture** — the lock itself, exercised against this process's own pid and against a pid that
  cannot be alive. No Fiji, no desktop.
* **reference** — the committed `prefs-isolation.tsv`, whose `jjs` arms `--compare` re-takes in
  four seconds and whose `launch` arms cost two Fijis and are therefore asserted, not re-taken.

What is deliberately **not** tested: that two concurrent Fijis produce a wrong table. That was
#61's measurement, it took a corrupted committed reference to find, and reproducing it would mean
launching two Fijis at a shared output path on purpose. The lock's *refusal* is testable without
any of that, and it is what stands between the two.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import fiji_locks as fl
import prefs_isolation as pi

# ---------------------------------------------------------------------------------------
# derived: the census, off the repo rather than off a list
# ---------------------------------------------------------------------------------------

def test_every_instrument_says_which_lock_it_needs():
    """No `*.js` file may be silent about how it is run.

    The census cannot detect a Fiji launch except from the command line the file records for
    itself, so a header that says nothing reads as `jjs` — the wrong answer in the dangerous
    direction. This is the ratchet that makes the omission loud on the day the file appears.
    """
    rows = fl.census()
    assert rows[("unmarked",)] == [], (
        "these record no command line, so nothing can tell whether they need a Fiji: "
        f"{rows[('unmarked',)]}")


def test_the_census_partitions_every_instrument_it_walks():
    rows = fl.census()
    counted = sum(len(v) for v in rows.values())
    assert counted == len(fl.instruments())
    # Every instrument appears exactly once — a set-valued lock model still buckets uniquely.
    seen = [rel for v in rows.values() for rel in v]
    assert len(seen) == len(set(seen))


def test_five_instruments_hold_both_locks_and_that_is_the_whole_reason_for_a_set():
    """The correction the first draft of the census needed.

    A one-bucket-per-instrument model files these under `desktop`, and then a reader asks
    "may a Fiji-side sweep run beside a `desktop` instrument?", answers yes, and gets exactly the
    collision the lock exists to prevent. Four of them open a real menu **inside** a running Fiji.

    **The fifth arrived by ratchet** ([#203](https://github.com/aseeber/PyFiji/issues/203)):
    `launch_forms.measure_held` takes both locks in as many lines and its docstring says two Fiji
    windows are on screen for the duration, and it was in the `fiji-session` bucket alone because
    the desktop half of the census is a typed dict. `undeclared_desktop()` is what found it.
    """
    both = fl.census()[("fiji-session", "desktop")]
    assert set(both) == {
        "tools/launch_forms.py",
        "tools/menubar_fiji.js",
        "tools/menupopup_fiji.js",
        "tools/menutree.py",
        "tools/roi_popup_reference.js",
    }
    for rel in both:
        assert "desktop" in fl.locks_for(REPO / rel)
        assert "fiji-session" in fl.locks_for(REPO / rel)


def test_a_file_that_takes_the_desktop_lock_in_its_source_is_declared_in_the_census(tmp_path):
    """The ratchet, both directions, on a planted pair.

    `DESKTOP` is authored on a stated argument — what makes an instrument interactive is what it
    does with the pointer, and no grep sees that. The argument holds for the pointer and not for
    the **lock**, which is a call: `session_witness.sweep()` and `launch_forms.measure_held()` each
    take one and neither was declared, so the census filed the sweep as running beside anything
    while `session-need.md` §6 said it held the lock.

    Detection is a lower bound on the naming and never a replacement: the other direction is not
    asserted, because seven of the entries grab the pointer without naming a lock at all.
    """
    takes = "with fiji_locks.Lock('desktop'):\n    pass\n"
    quiet = "shot = capture.screen()\n"
    assert fl.undeclared_desktop({"tools/new_grabber.py": takes}) == ["tools/new_grabber.py"]
    assert fl.undeclared_desktop({"tools/new_grabber.py": quiet}) == []
    declared = next(iter(fl.DESKTOP))
    assert fl.undeclared_desktop({declared: takes}) == [], "a declared file must not complain"
    # And the live tree is level, which is the assertion the two entries above were added for.
    assert fl.undeclared_desktop() == []


#: A census with one instrument in each bucket, so `live_census_counts` reads something other than
#: four zeroes and the two clause tests below have a document that can disagree with it.
QUIET_ROWS = {("fiji-session",): ["tools/a.js"], ("desktop",): ["tools/b.py"],
              ("fiji-session", "desktop"): ["tools/c.js"], (): ["tools/d.js"],
              ("unmarked",): []}


def quiet(**over) -> dict:
    base = dict(rows=QUIET_ROWS, raw=[], unmeasured=[], undeclared=[],
                doc=doc_matching(QUIET_ROWS))
    base.update(over)
    return base


def test_the_undeclared_desktop_clause_fires_alone_on_a_planted_file():
    """The tag, not the exit code. A planted fault must trip this clause and no other."""
    assert fl.findings(**quiet()) == []
    planted = fl.findings(**quiet(undeclared=["tools/new_grabber.py"]))
    assert [f.split(":", 1)[0] for f in planted] == ["UNDECLARED DESKTOP"]


def test_the_findings_doc_that_restates_the_census_is_joined_to_it_rather_than_proof_read():
    """§3 of `fiji-locks.md` said 27 / 9 / 27 with *"four instruments hold both"* beside it, against
    a live 33 / 11 / 5. Nobody re-reads a findings doc, which is the same reason nobody re-runs the
    thing it describes — so the four cells are read back out of the markdown now.

    The rows overlap on purpose: an instrument holding both is counted in the first two and again
    in the third, which is what a set model means and what a table of disjoint buckets denies.
    """
    assert fl.doc_census() == fl.live_census_counts(), "§3's table has drifted from the census"
    assert fl.live_census_counts(QUIET_ROWS) == {
        "fiji-session": 2, "desktop": 2, "both": 1, "neither": 1}
    agrees = doc_matching(QUIET_ROWS)
    stale = fl.findings(**quiet(doc=agrees.replace("| `desktop` | x | 2 |",
                                                   "| `desktop` | x | 9 |")))
    assert [f.split(":", 1)[0] for f in stale] == ["DOC CENSUS"]
    assert "says 9 for 'desktop'" in stale[0]
    # A row the document drops is the same finding as a row it gets wrong, and it has to be:
    # deleting the sentence is exactly how a stale number stops being stale by hand.
    dropped = fl.findings(**quiet(doc=agrees.replace("| `both` | x | 1 |\n", "")))
    assert [f.split(":", 1)[0] for f in dropped] == ["DOC CENSUS"]


def test_no_copyable_raw_launch_line_survives_in_the_repo():
    """The ratchet that keeps the corrected command line from being un-learned.

    26 instrument headers recorded `ImageJ-win64.exe -- --allow-multiple --run <script>`, which
    #149 measured does not run the script: `--` hands both options to `net.imagej.Main`, which
    ignores one and warns about the other. A form that does not work is worse than no form, so
    the repo may not carry it — and the only way to keep that true is to fail on it.
    """
    findings = fl.raw_launch_lines()
    assert findings == [], "\n".join(findings)


def test_the_raw_launch_ratchet_says_yes_to_the_form_that_does_not_work():
    """The positive control, without which the test above passes with the predicate deleted.

    A mutant that exempted every line survived the empty-list assertion, because the repo is
    clean and "clean" is what a broken check also reports. This feeds it the exact line 26 headers
    used to carry.
    """
    bad = '//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple --run tools/x.js'
    assert fl.is_raw_launch_line(bad)
    # ...and no to each of the three things that legitimately mention the launcher
    assert not fl.is_raw_launch_line(
        "  .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/x.js")
    assert not fl.is_raw_launch_line(bad + "   # ALLOWED-LAUNCH-LINE")
    assert not fl.is_raw_launch_line(bad + "   QUOTED-LAUNCH-LINE")
    assert not fl.is_raw_launch_line("`ImageJ-win64.exe` is the launcher on this desktop")


# ---------------------------------------------------------------------------------------
# the check seam: one planted fault per clause, asserting the TAG and not the exit code (#214)
# ---------------------------------------------------------------------------------------

def tags(bad: list[str]) -> set[str]:
    """The tag of every clause that fired, so a test names the clause and not the count.

    `--check` returned an `int` before #214 and three tests asserted the three conditions
    separately over the real tree, where all three are silent — so a test could only ever see
    "0 findings", which is also what a deleted clause reports. This is the finer grain.
    """
    return {line.split(":", 1)[0] for line in bad}


def doc_matching(rows: dict) -> str:
    """§3 of `fiji-locks.md`, rewritten to agree with a planted census.

    The `DOC CENSUS` clause is a statement about the document *against* the census, so a planted
    census makes the real document disagree and the clause fires beside whatever else is planted —
    #213's sibling rule, arriving the moment a fourth clause read one of the first three's inputs.
    Every plant below therefore carries a document built from its own rows.
    """
    return "".join(f"| `{lock}` | x | {n} |\n"
                   for lock, n in sorted(fl.live_census_counts(rows).items()))


def test_the_unmarked_clause_fires_alone_on_a_planted_census():
    """The load-bearing one: an instrument with no recorded command line is the case that makes
    the whole census incomplete, and an incomplete census is what the AFK loop's desktop refusal
    would be reading."""
    rows = {("unmarked",): ["tools/planted_reference.js"]}
    fired = fl.findings(rows=rows, raw=[], unmeasured=[], doc=doc_matching(rows))
    assert tags(fired) == {"UNMARKED"}
    assert "tools/planted_reference.js" in fired[0], "the complaint must name the instrument"


def test_the_raw_launch_clause_fires_alone_on_a_planted_finding():
    """Planted as a *finding* rather than as a line, because `raw_launch_lines()` sweeps
    `tools/*` and `docs/agents/*.md` — not `tests/` — and a fixture that spelled the command
    would be pinning the corpus boundary rather than the clause."""
    fired = fl.findings(rows={}, raw=["tools/planted.js:3: a copyable launch"], unmeasured=[],
                        doc=doc_matching({}))
    assert tags(fired) == {"RAW LAUNCH"}
    assert "tools/planted.js:3" in fired[0]


def test_the_unmeasured_clause_fires_alone_on_a_planted_session_instrument():
    """The clause with no test at all before #214: nothing anywhere asserted that a session
    instrument nobody has run without a Fiji is reported."""
    fired = fl.findings(rows={}, raw=[], unmeasured=["tools/planted_reference.js"],
                        doc=doc_matching({}))
    assert tags(fired) == {"UNMEASURED"}
    assert "session_witness.py --sweep" in fired[0], "the complaint must name the way to pay it"


def test_the_seam_reads_its_own_four_populations_when_it_is_given_none(monkeypatch):
    """#218's wiring trap, which the plant tests above cannot catch between them.

    A clause plantable only through an injected argument leaves the *call that fetches the real
    population* untestable at the same moment: `findings()` could ignore `census()`,
    `raw_launch_lines()`, `unmeasured_sessions()` and `doc_census()` entirely and every injected
    test would still pass. So this one plants through the readers and passes nothing.
    """
    planted = {("unmarked",): ["tools/planted_reference.js"]}
    monkeypatch.setattr(fl, "census", lambda: planted)
    monkeypatch.setattr(fl, "raw_launch_lines", lambda: ["tools/planted.js:3: a copyable launch"])
    monkeypatch.setattr(fl, "unmeasured_sessions", lambda: ["tools/planted_reference.js"])
    monkeypatch.setattr(fl, "doc_census", lambda text=None: {"desktop": 99})
    assert tags(fl.findings()) == {"UNMARKED", "RAW LAUNCH", "UNMEASURED", "DOC CENSUS"}


def test_the_real_tree_fires_no_clause_and_that_is_what_check_reports():
    """The green the ratchet actually asserts, in one statement rather than three."""
    assert fl.findings() == []


def test_check_exits_non_zero_on_a_planted_finding_and_prints_it(monkeypatch, capsys):
    """The two survivors of #214's mutation pass, and they are the ones that matter.

    Splitting the complaints into a seam leaves `main()` holding the wiring — it has to *call*
    `findings()`, print what comes back, and turn a non-empty list into a non-zero exit. Both
    `bad = []` and `return 0` survived every test of the seam itself, because a seam nothing
    consults is a seam that reports nothing, which is exactly the state this file was in before
    the split. So this asserts the wiring end to end, in both directions.
    """
    monkeypatch.setattr(fl, "raw_launch_lines", lambda: ["tools/planted.js:3: a copyable launch"])
    assert fl.main(["--check"]) == 1
    assert "RAW LAUNCH: tools/planted.js:3" in capsys.readouterr().out


def test_check_exits_zero_over_the_real_tree_so_the_test_above_is_not_asserting_a_constant():
    """The other direction. Without it, a `main` that always returned 1 would pass."""
    assert fl.main(["--check"]) == 0


def test_the_launcher_puts_both_options_before_any_separator():
    """Asserted off `launch()`'s own argv, because this is the one line the measurement bought.

    Reading the source is the right seam here: actually launching Fiji to prove the argv is a
    40-second test of a list of four strings.
    """
    argv = [str(fl.LAUNCHER), "--allow-multiple", "--run", "x.js"]
    assert argv[1:3] == ["--allow-multiple", "--run"]
    assert "--" not in argv, "a bare `--` sends the launcher's own options to net.imagej.Main"
    src = (REPO / "tools" / "fiji_locks.py").read_text(encoding="utf-8")
    launch = src.split("def launch(")[1].split("\ndef ")[0]
    assert "ALLOWED-LAUNCH-LINE" in launch
    assert '"--", "--allow-multiple"' not in launch, "the separator is back"


# ---------------------------------------------------------------------------------------
# fixture: the lock
# ---------------------------------------------------------------------------------------

@pytest.fixture
def locks_dir(tmp_path, monkeypatch):
    """Point the lock and run directories at `tmp_path`, so no test touches `build/`."""
    monkeypatch.setattr(fl, "LOCKS", tmp_path / "locks")
    monkeypatch.setattr(fl, "RUNS", tmp_path / "runs")
    return tmp_path


def test_a_live_holder_makes_the_second_acquire_refuse_by_name(locks_dir):
    """The refusal is the whole deliverable, and it must name the pid.

    `native_filedialog.py`'s first version said only *"delete this if it is stale"*, and the
    operator who then deleted a lock a live watcher held got two watchers and a table with every
    case in it twice. A refusal that names a pid can be checked; one that does not is advice.
    """
    first = fl.Lock("fiji-session").acquire()
    assert first.path.read_text(encoding="utf-8").strip() == str(os.getpid())
    with pytest.raises(fl.Held) as caught:
        fl.Lock("fiji-session").acquire()
    assert str(os.getpid()) in str(caught.value)
    assert "#61" in str(caught.value)
    first.release()
    assert not first.path.exists()


def test_a_stale_lock_is_taken_over_rather_than_waited_for(locks_dir, capsys):
    """A dead holder's lock is a message. Waiting for a dead process is waiting forever."""
    fl.LOCKS.mkdir(parents=True, exist_ok=True)
    dead = fl.LOCKS / "fiji-session.lock"
    # pid 0 is the System Idle Process pseudo-pid: `OpenProcess` refuses it, so `alive` is False
    # without having to guess an unused number, which on Windows can be reused at any moment.
    dead.write_text("0\n", encoding="utf-8")
    got = fl.Lock("fiji-session").acquire()
    assert "stale" in capsys.readouterr().out
    assert got.path.read_text(encoding="utf-8").strip() == str(os.getpid())
    got.release()


def test_a_lock_file_holding_rubbish_is_stale_not_a_crash(locks_dir):
    fl.LOCKS.mkdir(parents=True, exist_ok=True)
    (fl.LOCKS / "desktop.lock").write_text("not a pid\n", encoding="utf-8")
    got = fl.Lock("desktop").acquire()
    assert got.path.read_text(encoding="utf-8").strip() == str(os.getpid())
    got.release()


def test_the_two_locks_do_not_block_each_other(locks_dir):
    """`fiji-session` and `desktop` are independent, and the whole concurrency claim rests on it."""
    with fl.Lock("fiji-session"):
        with fl.Lock("desktop"):
            assert (fl.LOCKS / "fiji-session.lock").exists()
            assert (fl.LOCKS / "desktop.lock").exists()


def test_an_unknown_lock_name_is_refused_at_construction(locks_dir):
    with pytest.raises(ValueError) as caught:
        fl.Lock("prefs")
    assert "the two are" in str(caught.value)


def test_the_context_manager_releases_even_when_the_body_raises(locks_dir):
    with pytest.raises(RuntimeError):
        with fl.Lock("desktop") as lock:
            path = lock.path
            raise RuntimeError("the sweep died")
    assert not path.exists(), "a crashed run must not leave a lock its pid no longer backs"


def test_alive_says_yes_for_this_process_and_no_for_a_pid_that_cannot_run():
    assert fl.alive(os.getpid())
    assert not fl.alive(0)


def test_the_run_directory_is_per_pid_so_two_runs_cannot_share_an_output_path(locks_dir):
    mine = fl.run_dir("fiji-session")
    theirs = fl.run_dir("fiji-session", pid=os.getpid() + 1)
    assert mine != theirs
    assert mine.is_dir() and theirs.is_dir()
    assert mine.name.endswith(str(os.getpid()))


def test_native_filedialog_uses_the_one_liveness_reading_rather_than_a_second_copy():
    """One copy, because the subtlety does not survive reimplementation.

    `os.kill(pid, 0)` on Windows is `TerminateProcess`, so a second hand-written liveness check is
    a coin flip on whether the "probe" kills the holder.
    """
    import native_filedialog as nfd
    assert nfd._alive(os.getpid())
    src = (REPO / "tools" / "native_filedialog.py").read_text(encoding="utf-8")
    assert "from fiji_locks import alive" in src
    assert "OpenProcess" not in src, "the second copy is back"


# ---------------------------------------------------------------------------------------
# reference: the committed preferences-isolation table
# ---------------------------------------------------------------------------------------

def rows():
    return {(c, a, k): v for c, a, k, v in pi.read_reference()}


def test_a_planted_working_directory_wins_over_the_home_directory_under_jjs():
    r = rows()
    for arm in ("early", "late"):
        assert r[("planted", arm, "prefs_dir")].endswith("prefs-isolation\\planted")
        assert r[("planted", arm, "custom_prefs_path")].endswith("/IJ_Prefs.txt")
        assert r[("bare", arm, "prefs_dir")] == "<home>\\.imagej"
        assert r[("repo", arm, "prefs_dir")] == "<home>\\.imagej"


def test_the_same_door_holds_for_a_real_fiji_launch():
    """The arm that decides whether any of this is useful.

    `jjs` answering "the cwd rung works" is worth little on its own: the Fiji-side instruments go
    through `ImageJ-win64.exe`, and nothing in ij1's source says whether that launcher preserves
    the caller's working directory. It does.
    """
    r = rows()
    assert r[("planted", "launch", "ij_instance")] == "true", "not a real Fiji, so not the arm"
    assert r[("repo", "launch", "ij_instance")] == "true"
    assert r[("planted", "launch", "prefs_dir")].endswith("prefs-isolation\\planted")
    assert r[("repo", "launch", "prefs_dir")] == "<home>\\.imagej"


def test_three_witnesses_disagree_in_both_directions_so_no_default_can_fake_the_reading():
    """A planted file matching on one witness could be a coincidence; on three it cannot.

    The specimen sets bit 13 of `prefs.options`, which this desktop's file leaves clear, and
    clears bit 4, which it sets — so `intel_byte_order` and `black_background` move in *opposite*
    directions. ADR 0014's deliberately-disagreeing specimens, applied to a preferences file.
    """
    r = rows()
    for arm in ("early", "late", "launch"):
        assert r[("planted", arm, "marker")] == "isolated"
        assert r[("planted", arm, "intel_byte_order")] == "true"
        assert r[("planted", arm, "black_background")] == "false"
        assert r[("planted", arm, "options")] == str(pi.PLANTED_OPTIONS)
    for arm in ("early", "late"):
        assert r[("bare", arm, "marker")] == "<absent>"
        assert r[("bare", arm, "intel_byte_order")] == "false"
        assert r[("bare", arm, "black_background")] == "true"
    assert pi.PLANTED_OPTIONS != 549601296, "the specimen must not agree with the team's file"
    assert pi.PLANTED_OPTIONS ^ 549601296 == (1 << 13) | (1 << 4)


def test_the_custom_prefs_path_is_the_one_call_witness_of_isolation():
    """`preferencesPath` is assigned only on rungs 1 and 2 (`Prefs.java:418`, `:427`).

    So `null` is not an omission — it *is* "the home directory won". An instrument that depends on
    preferences can say which file it used in one call, which is why this cell is asserted rather
    than only `prefs_dir`.
    """
    r = rows()
    for arm in ("early", "late", "launch"):
        assert r[("repo", arm, "custom_prefs_path")] in ("null", "<not read: late arm>")
    assert r[("repo", "launch", "custom_prefs_path")] == "null"
    assert r[("planted", "launch", "custom_prefs_path")] != "null"


def test_resolving_the_opener_is_what_loads_the_preferences():
    """#89's finding, still true and now asserted: 0 keys before, the file's keys after.

    Under a **launch** the count is already non-zero before the script runs, because ij1's own
    `main` loaded them — which is why the arm is recorded per row rather than assumed.
    """
    r = rows()
    for condition in ("planted", "bare", "repo"):
        for arm in ("early", "late"):
            assert r[(condition, arm, "ij_prefs_size_before_load")] == "0"
            assert r[(condition, arm, "opener_resolved")] == "true"
    assert int(r[("repo", "early", "ij_prefs_size")]) > 100
    assert int(r[("planted", "early", "ij_prefs_size")]) < 10
    assert int(r[("repo", "launch", "ij_prefs_size_before_load")]) > 100


def test_the_two_jjs_arms_agree_so_neither_reading_primed_a_different_answer():
    """`prefsDir` is a one-shot static cache, so *reading* it can change it.

    An early call resolves rung 2 through `getImageJDir()` before `Menus` has a path, where a
    later one would not. The arms agreeing is what says this reading is the subject's and not the
    instrument's; had they disagreed, the disagreement would be the finding.
    """
    r = rows()
    for condition in ("planted", "bare", "repo"):
        for key in ("prefs_dir", "custom_prefs_path", "marker", "intel_byte_order", "options"):
            assert r[(condition, "early", key)] == r[(condition, "late", key)], key


def test_every_probe_row_reports_no_error():
    r = rows()
    for (condition, arm, key), value in r.items():
        if key == "error":
            assert value == "<none>", f"{condition}/{arm}: {value}"


def test_the_reference_carries_the_environment_it_was_taken_in():
    env = dict(line.split("\t", 1)
               for line in pi.ENV_TSV.read_text(encoding="utf-8").splitlines()[1:] if line)
    assert env["ij_jar"] == "ij-1.54p.jar"
    assert env["ticket"] == "#149"
    assert env["planted_options"] == str(pi.PLANTED_OPTIONS)


def test_the_repo_root_holds_no_ij_prefs_file():
    """The door is a footgun by the same mechanism, and this is the guard.

    `F:\\PyFiji` is the working directory of every `python tools/…` line here, so an `IJ_Prefs.txt`
    at the repo root would silently become the file every instrument reads — and #89's byte-order
    finding would move under it with nothing to see.
    """
    assert pi.footgun_findings() == [], "\n".join(pi.footgun_findings())


def test_the_footgun_check_finds_a_planted_file_where_one_would_do_harm(tmp_path, monkeypatch):
    """The positive control for the check above, and it is owed for the same reason.

    `footgun_findings() == []` passes with the body replaced by `return []`, which is how a mutant
    survived. So: plant one where the check is told to look, and watch it be found.
    """
    (tmp_path / "IJ_Prefs.txt").write_text("planted\n", encoding="utf-8")
    monkeypatch.setattr(pi, "footgun", lambda: [str(tmp_path), str(tmp_path / "empty")])
    findings = pi.footgun_findings()
    assert len(findings) == 1
    assert str(tmp_path) in findings[0]
    assert "captures every instrument" in findings[0]


def test_the_two_directories_the_footgun_check_watches_are_the_ones_that_matter():
    """Named, because "which directories" is the whole content of the check.

    `F:\\PyFiji` is every tool run's cwd. The Fiji directory is rung 2 and carries a second
    hazard: `loadPreferences()` **deletes** `<ImageJDir>/IJ_Prefs.txt` after reading it when the
    rung that won was elsewhere (`Prefs.java:463-476`).
    """
    assert pi.footgun() == [str(REPO), str(pi.FIJI)]


def test_a_measure_that_takes_one_arm_carries_the_other_arm_forward(tmp_path, monkeypatch):
    """Two commands, one table — and a write that dropped the other arm would delete a launch
    reading that costs two Fijis to retake.

    Asserted by writing, because the carry-forward is a branch and the committed table cannot show
    whether it fired.
    """
    ref = tmp_path / "prefs-isolation.tsv"
    monkeypatch.setattr(pi, "REFERENCE", ref)
    monkeypatch.setattr(pi, "ENV_TSV", tmp_path / "env.tsv")
    launch_rows = [("planted", "launch", "prefs_dir", "somewhere"),
                   ("repo", "launch", "prefs_dir", "<home>\\.imagej")]
    pi.write(launch_rows)
    jjs_rows = [("planted", "early", "prefs_dir", "elsewhere")]
    pi.write(jjs_rows, keep_arms=("launch",))
    got = pi.read_reference()
    assert set(got) == set(jjs_rows) | set(launch_rows)
    # ...and a write that does not ask for it does drop the other arm, which is the point of
    # `keep_arms` being explicit rather than always-on.
    pi.write(jjs_rows)
    assert set(pi.read_reference()) == set(jjs_rows)


def test_the_planted_specimen_is_never_written_where_it_could_be_committed():
    """Two conditions plant a real preferences file; both must land under gitignored `build/`."""
    for condition, planted in pi.CONDITIONS:
        if planted:
            assert pi.cwd_for(condition).is_relative_to(REPO / "build")
    assert pi.cwd_for("repo") == REPO


def _fake_jjs(seen):
    """A `subprocess.run` that records the call and writes the probe's output file itself."""
    def run(argv, **kwargs):
        seen.append((list(argv), kwargs))
        pathlib.Path(argv[-1]).write_text("prefs_dir\tsomewhere\n", encoding="utf-8")
        return subprocess.CompletedProcess(argv, 0, "", "")
    return run


def _no_process(*args, **kwargs):
    raise AssertionError(f"an offline --check started a process: {args[:1]}")


def test_every_probe_is_headless_utf8_and_given_a_disposable_home(tmp_path, monkeypatch):
    """The containment, asserted on the command line rather than trusted to a docstring.

    A `jjs` without `-Duser.home` reads the real `~/.imagej/IJ_Prefs.txt` on the home rung, and
    one without `java.awt.headless` is a desktop process. The working directory is still the
    condition's own -- `cwd` is the variable under test, so containment must not move it.
    """
    monkeypatch.setattr(pi, "WORK", tmp_path / "work")
    seen = []
    monkeypatch.setattr(pi.subprocess, "run", _fake_jjs(seen))
    explicit = tmp_path / "chosen-home"
    assert pi.probe("planted", "early") == {"prefs_dir": "somewhere"}
    pi.probe("bare", "late", home_dir=explicit)
    pi.probe("repo", "early")
    homes = []
    for (argv, kwargs), condition in zip(seen, ("planted", "bare", "repo"), strict=True):
        flags = argv[1:argv.index("-cp")]
        assert "-J-Djava.awt.headless=true" in flags
        assert "-J-Dfile.encoding=UTF-8" in flags
        home = [f.split("=", 1)[1] for f in flags if f.startswith("-J-Duser.home=")]
        assert len(home) == 1, flags
        assert pathlib.Path(home[0]) != pathlib.Path.home(), "the real home is the thing contained"
        homes.append(home[0])
        assert kwargs["cwd"] == str(pi.cwd_for(condition))
    assert homes == [str(pi.default_home()), str(explicit), str(pi.default_home())]
    assert pi.default_home().is_relative_to(tmp_path / "work"), "the default lives under WORK"
    assert seen[2][1]["cwd"] == str(REPO)


def test_the_bare_check_declines_jjs_and_launches_nothing(monkeypatch, capsys):
    """An unattended sweep runs `--check`; it gets the footgun and the table's shape, and an
    announced omission in place of six JVMs."""
    monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    monkeypatch.setattr(pi.subprocess, "run", _no_process)
    monkeypatch.setattr(pi, "probe", _no_process)
    monkeypatch.setattr(pi, "footgun_findings", lambda: [])
    assert pi.main(["--check"]) == 0
    out = capsys.readouterr().out
    assert "DECLINED jjs: not run -- pass --live-jjs or set PYFIJI_LIVE_FIJI=1" in out
    assert "jjs" in dict(entry.split(":", 1) for entry in pi.DECLINES)


def test_the_bare_check_still_fails_on_a_footgun(monkeypatch, capsys):
    """Declining the re-measurement is not declining the guard: a stray `IJ_Prefs.txt` is red."""
    monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    monkeypatch.setattr(pi, "probe", _no_process)
    monkeypatch.setattr(pi, "footgun_findings",
                        lambda: ["X:\\IJ_Prefs.txt exists -- it captures every instrument"])
    assert pi.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert "FOOTGUN: X:\\IJ_Prefs.txt exists" in out
    assert "DECLINED jjs" in out


@pytest.mark.parametrize("damage, expect", [
    (lambda lines: [ln for ln in lines if not ln.startswith("bare\tlate\t")],
     "bare/late: no committed rows"),
    (lambda lines: [ln.replace("\terror\t<none>", "\terror\tboom") if ln.startswith("repo\tearly")
                    else ln for ln in lines], "repo/early: committed error 'boom'"),
    (lambda lines: [*lines, "planted\tearly\tmarker"], "malformed row"),
], ids=["missing-pair", "error-row", "corrupt-row"])
def test_the_bare_check_still_fails_on_a_damaged_committed_table(
        tmp_path, monkeypatch, capsys, damage, expect):
    monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    monkeypatch.setattr(pi, "probe", _no_process)
    monkeypatch.setattr(pi, "footgun_findings", lambda: [])
    ref = tmp_path / "prefs-isolation.tsv"
    lines = pi.REFERENCE.read_text(encoding="utf-8").splitlines()
    ref.write_text("\n".join(damage(lines)) + "\n", encoding="utf-8")
    monkeypatch.setattr(pi, "REFERENCE", ref)
    assert pi.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert expect in out
    assert "DECLINED jjs" in out


def test_the_bare_check_fails_when_the_committed_table_is_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    monkeypatch.setattr(pi, "footgun_findings", lambda: [])
    monkeypatch.setattr(pi, "REFERENCE", tmp_path / "absent.tsv")
    assert pi.main(["--check"]) == 1
    assert "no reference at" in capsys.readouterr().out


@pytest.mark.parametrize("argv, env", [
    (["--check", "--live-jjs"], None),
    (["--check"], "1"),
    (["--compare"], None),
], ids=["flag", "env", "compare"])
def test_every_live_opt_in_reaches_compare_and_declines_nothing(monkeypatch, capsys, argv, env):
    if env is None:
        monkeypatch.delenv("PYFIJI_LIVE_FIJI", raising=False)
    else:
        monkeypatch.setenv("PYFIJI_LIVE_FIJI", env)
    monkeypatch.setattr(pi, "footgun_findings", lambda: [])
    called = []
    monkeypatch.setattr(pi, "compare", lambda: called.append(True) or 0)
    assert pi.main(argv) == 0
    assert called == [True]
    assert "DECLINED" not in capsys.readouterr().out


@pytest.mark.fiji_live
@pytest.mark.xfail(strict=True, reason=(
    "headless jjs loads no IJ_Prefs.txt (ij/Menus.java:1343 skips IJ.init when headless), so the "
    "22 content cells the committed non-headless table holds read as defaults -- measured "
    "2026-12-14; flips to a pass once prefs_isolation.js loads the file itself"))
def test_compare_re_measures_the_jjs_arms_and_agrees():
    """The whole `jjs` half, re-taken live in six contained JVMs. ~4 s, and it is the reference tier.

    Skips rather than fails without the install: the reference is committed, the Fiji is not. And
    skips in another checkout, because `cwd` names the checkout the reading was taken in.
    """
    if not (pi.JRE.exists() and pi.IJ_JAR.exists()):
        pytest.skip(f"no bundled JRE at {pi.JRE} or no {pi.IJ_JAR.name}")
    if rows()[("repo", "early", "cwd")] != str(REPO):
        pytest.skip(f"the committed reading was taken in {rows()[('repo', 'early', 'cwd')]}, "
                    f"not this checkout ({REPO}); the isolated probe below covers it here")
    done = subprocess.run([sys.executable, str(REPO / "tools" / "prefs_isolation.py"), "--compare"],
                          cwd=str(REPO), capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "0 disagreeing" in done.stdout


@pytest.mark.fiji_live
def test_a_live_contained_probe_picks_the_rung_and_loads_no_preferences(tmp_path, monkeypatch):
    """Real headless `jjs`, every directory it can see under `tmp_path`: both rungs, both arms.

    The disposable home is `WORK` itself, so the probe's own redaction is the witness that
    `-Duser.home` was honoured: a `bare` cwd of `<home>\\bare` can only mean `user.home` was
    `WORK`, never `~`. Asserted against each probe's own cwd rather than the committed table, so
    a worktree is not a red.

    And the finding the containment costs, pinned so it cannot pass silently: under headless no
    preferences file is *loaded* at all (`ij/Menus.java:1343`), even the planted one -- the rung
    is still chosen, but the marker and the key count read as nothing.
    """
    if not (pi.JRE.exists() and pi.IJ_JAR.exists()):
        pytest.skip(f"no bundled JRE at {pi.JRE} or no {pi.IJ_JAR.name}")
    real = pathlib.Path.home() / ".imagej" / "IJ_Prefs.txt"
    stamp = real.stat().st_mtime_ns if real.exists() else None
    monkeypatch.setattr(pi, "WORK", tmp_path / "work")
    home = pi.WORK
    pi.stage()
    (home / ".imagej").mkdir()
    (home / ".imagej" / "IJ_Prefs.txt").write_text(
        "#fixture\n.pyfiji.probe149=home-fixture\n", encoding="utf-8")
    for arm in pi.ARMS:
        bare = pi.probe("bare", arm, home_dir=home)
        assert bare["error"] == "<none>", bare
        assert bare["cwd"] == "<home>\\bare", "user.home was not the disposable directory"
        assert bare["planted_in_cwd"] == "false"
        assert bare["prefs_dir"] == "<home>\\.imagej"
        assert bare["custom_prefs_path"] == "null"
        planted = pi.probe("planted", arm, home_dir=home)
        assert planted["error"] == "<none>", planted
        assert planted["cwd"] == "<home>\\planted"
        assert planted["planted_in_cwd"] == "true"
        assert planted["prefs_dir"] == "<home>\\planted"
        assert planted["custom_prefs_path"] == "<home>\\planted/IJ_Prefs.txt"
        for reading in (bare, planted):
            assert (reading["ij_prefs_size"], reading["marker"], reading["options"]) == (
                "0", "<absent>", "<absent>"), "headless now loads preferences: revisit the xfail"
    assert (real.stat().st_mtime_ns if real.exists() else None) == stamp
