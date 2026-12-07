"""The destination oracle's verdict, graded on the real tree, and the one exemption it makes.

`.claude/ralph/destination_check.py` is loop infrastructure rather than a `tools/*.py`, so it is
outside `check_sweep`'s population and `check_clauses` never sees it. That made it the one grader
in the merge gate that nothing graded, and #300 is what that cost: it went red on a ticket that
had done its whole job, because its criterion said *"leave the backlog"* and an honest
transcription of `ij.plugin.GelAnalyzer` left four rows refusing by a named mechanism.

Every row these tests use is **derived from the partition at test time**, never named as a
literal -- the first `runs`, `NotBuilt`, `NeedsMechanism` and `an unbuilt arm` row the walk
finds -- so a row landing tomorrow moves the pick and not the verdict. The one literal is
`Help > Update ImageJ...`, which `tests/test_no_faithful_form.py` already pins as the single
ruled row.
"""

import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / ".claude" / "ralph"))

import command_survey as cs          # noqa: E402
import destination_check as oracle   # noqa: E402
import emit_tickets as emitter       # noqa: E402

THE_RULED_ROW = "Help > Update ImageJ..."


@pytest.fixture(scope="module")
def tree(app):
    """One walk per module: `pyfiji_rows` builds a real menu bar and the survey memoises it."""
    ours, commands = cs.pyfiji_rows()
    bucket = {r["path"]: cs.classify_row(r, commands) for r in ours}
    return ours, commands, bucket


def first_in(bucket, name):
    hits = sorted(p for p, b in bucket.items() if b == name)
    if not hits:
        pytest.skip(f"no row classifies {name!r} on this tree")
    return hits[0]


# ---- the exemption, pinned in both directions ----------------------------------------------

def test_the_exemption_is_one_backlog_bucket_and_it_is_the_one_the_survey_grades():
    """`DISCHARGED_IN_PLACE` must stay inside `BACKLOG` -- an exemption for a bucket the backlog
    no longer holds is dead vocabulary -- and it must be the bucket whose refusals
    `report_mechanism_queue` grades by name, or the exemption is a hole rather than a rule."""
    assert set(oracle.DISCHARGED_IN_PLACE) <= set(cs.BACKLOG)
    assert oracle.DISCHARGED_IN_PLACE == ("NeedsMechanism",)
    assert "NeedsMechanism" in cs.REFUSALS


def test_undischarged_is_the_backlog_minus_the_exemption_and_keeps_the_unbuilt_arm():
    undis = oracle.undischarged_buckets(cs)
    assert set(undis) == set(cs.BACKLOG) - set(oracle.DISCHARGED_IN_PLACE)
    assert "NotBuilt" in undis
    assert cs.UNBUILT_ARM in undis, "one more branch of a class already here is the ticket's own work"
    assert "NeedsMechanism" not in undis


# ---- the verdict, one bucket at a time ----------------------------------------------------

def test_a_ruled_row_is_discharged(tree):
    ours, commands, bucket = tree
    assert bucket[THE_RULED_ROW] == "NoFaithfulForm"
    problems, reading = oracle.grade("(none)", [THE_RULED_ROW], ours, commands, cs)
    assert problems == []
    assert reading["out"] == 1 and reading["in_place"] == 0


def test_a_running_row_is_discharged(tree):
    ours, commands, bucket = tree
    path = first_in(bucket, "runs")
    problems, reading = oracle.grade("(none)", [path], ours, commands, cs)
    assert problems == []
    assert reading["out"] == 1


def test_a_refusal_naming_a_recognised_mechanism_is_discharged_and_counted_apart(tree):
    """The #300 case: the row stays in the backlog and the ticket is still done. The reading
    says which kind of done, so the log can tell seven refusals from seven builds."""
    ours, commands, bucket = tree
    path = first_in(bucket, "NeedsMechanism")
    assert path in {r["path"] for r in cs.backlog_rows(ours, commands)}
    problems, reading = oracle.grade("(none)", [path], ours, commands, cs)
    assert problems == []
    assert reading["in_place"] == 1 and reading["out"] == 0


def test_a_row_nobody_has_read_is_not_discharged_and_the_verdict_names_it(tree, monkeypatch):
    from pyfiji.ij1 import executer

    ours, commands, bucket = tree
    backlog_paths = {r["path"] for r in cs.backlog_rows(ours, commands)}
    path = next((p for p in sorted(bucket)
                 if bucket[p] == "NotBuilt" and p in backlog_paths), None)
    if path is None:
        # Batch 6 retired every non-floor NotBuilt row; plant one off the floor to exercise the gate.
        row = next(r for r in ours
                   if not r["path"].startswith("<") and bucket.get(r["path"]) == "runs"
                   and r["label"] not in cs.scope_floor())
        path = row["path"]
        cmd = row.get("command") or row["label"]
        monkeypatch.setitem(commands, cmd, (executer.NotBuilt, "ij.plugin.Example"))
    problems, _ = oracle.grade("(none)", [path], ours, commands, cs)
    assert len(problems) == 1
    assert "not discharged" in problems[0] and "NotBuilt" in problems[0] and path in problems[0]


def test_an_unbuilt_arm_is_the_tickets_own_work_and_stays_red(tree):
    ours, commands, bucket = tree
    path = first_in(bucket, cs.UNBUILT_ARM)
    problems, _ = oracle.grade("(none)", [path], ours, commands, cs)
    assert len(problems) == 1 and cs.UNBUILT_ARM in problems[0]


def test_a_removed_row_is_not_an_answered_row(tree):
    ours, commands, _ = tree
    problems, _ = oracle.grade("(none)", ["File > A Row Nobody Shows"], ours, commands, cs)
    assert len(problems) == 1 and "no longer shown" in problems[0]


def test_the_queue_check_reads_undischarged_rows_only(tree, monkeypatch):
    """A ticket whose name is still in the undischarged queue is red; the same name computed
    over the whole backlog is not what is asked, or #300's ticket could never go green while
    its four `NeedsMechanism` rows kept `ij.plugin.GelAnalyzer` a group."""
    from pyfiji.ij1 import executer

    ours, commands, bucket = tree
    # Live backlog is now 0; plant one undischarged row so the queue check still has a subject.
    assert oracle.undischarged_rows(cs, ours, commands) == []
    row = next(r for r in ours
               if not r["path"].startswith("<") and bucket.get(r["path"]) == "runs"
               and r["label"] not in cs.scope_floor())
    cmd = row.get("command") or row["label"]
    monkeypatch.setitem(commands, cmd, (executer.NotBuilt, "ij.plugin.Example"))
    left = oracle.undischarged_rows(cs, ours, commands)
    assert left
    name = cs.ticket_name(next(iter(cs.tickets(left))))
    problems, _ = oracle.grade(name, [], ours, commands, cs)
    assert problems == [f"the derived queue of undischarged rows still lists '{name}'"]
    problems, _ = oracle.grade("a ticket nobody computed", [], ours, commands, cs)
    assert problems == []


def test_the_count_the_stall_detector_reads_is_backlog_minus_in_place(tree):
    ours, commands, _ = tree
    backlog = cs.backlog_rows(ours, commands)
    in_place = sum(1 for r in backlog if r["bucket"] in oracle.DISCHARGED_IN_PLACE)
    assert len(oracle.undischarged_rows(cs, ours, commands)) == len(backlog) - in_place


# ---- the emitter, so the exemption cannot be gamed from the other side ----------------------

def test_the_emitter_never_raises_a_ticket_with_no_undischarged_row(tree):
    """A ticket whose rows all already refuse by a recognised mechanism would pass the oracle
    on arrival, so it must never be raised: the emitter's queue is computed over undischarged
    rows and every ticket it forms holds at least one."""
    ours, commands, _ = tree
    left = emitter.undischarged_rows(cs, ours, commands)
    queue = cs.tickets(left) if left else {}
    for key, ticket in queue.items():
        assert ticket["rows"], cs.ticket_name(key)
        assert all(r["bucket"] not in oracle.DISCHARGED_IN_PLACE for r in ticket["rows"])


def test_the_emitted_criterion_no_longer_asks_the_backlog_to_fall_by_exactly_n(tree, monkeypatch):
    from pyfiji.ij1 import executer

    ours, commands, bucket = tree
    # Live backlog is now 0; plant one undischarged row so the emitter body can be checked.
    assert emitter.undischarged_rows(cs, ours, commands) == []
    row = next(r for r in ours
               if not r["path"].startswith("<") and bucket.get(r["path"]) == "runs"
               and r["label"] not in cs.scope_floor())
    cmd = row.get("command") or row["label"]
    monkeypatch.setitem(commands, cmd, (executer.NotBuilt, "ij.plugin.Example"))
    left = emitter.undischarged_rows(cs, ours, commands)
    queue = cs.tickets(left)
    key, ticket = next(iter(queue.items()))
    body = emitter.body_for(key, ticket, len(left))
    assert "by exactly" not in body
    assert "destination_check.py" in body
    assert "NeedsMechanism" in body and "an unbuilt arm" in body
    assert oracle.marker(body, oracle.MARK + "-rows") == str(len(ticket["rows"]))


# ---- the marker reader -----------------------------------------------------------------------

def test_marker_reads_exactly_one_html_comment_and_nothing_else():
    body = "x <!-- pyfiji-ticket: a @ b -->\n<!-- pyfiji-ticket-rows: 3 -->\n<!-- other: z -->"
    assert oracle.marker(body, "pyfiji-ticket") == "a @ b"
    assert oracle.marker(body, "pyfiji-ticket-rows") == "3"
    assert oracle.marker(body, "pyfiji-ticket-paths") is None
