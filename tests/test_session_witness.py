"""`session_witness.findings()` against synthetic, in-memory inputs.

Every test injects all five inputs, so none reads the tree: the result is the same on `main`, in a
fresh worktree (where `hel1_spotf_spots.csv` has LF against the digest's CRLF) and on any OS.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import session_witness as sw


def run(committed=(), rows=(), digests=(), struct=(), fresh=()):
    return sw.findings(
        committed_rows={r[0] + "\t" + r[1]: r for r in committed},
        measured_rows=list(rows),
        measured_digests=list(digests),
        struct_findings=list(struct),
        fresh_findings=list(fresh),
    )


ROW = ("table_a", "reproduced", "same", "tool.py")
DIGEST = ("table_b", "digest", "abc123", "tool.py")


def test_matching_inputs_are_clean():
    assert run(committed=[ROW, DIGEST], rows=[ROW], digests=[DIGEST]) == []


def test_missing_committed_row():
    assert run(rows=[ROW]) == ["table_a: no committed row for verdict 'reproduced'"]


def test_missing_committed_digest_row():
    assert run(committed=[ROW], rows=[ROW], digests=[DIGEST]) == [
        "table_b: no committed row for verdict 'digest'"]


def test_drifted_committed_row():
    was = ("table_a", "reproduced", "old", "tool.py")
    assert run(committed=[was], rows=[ROW]) == ["table_a: committed 'old', measured 'same'"]


def test_drifted_committed_digest():
    was = ("table_b", "digest", "stale", "tool.py")
    assert run(committed=[was], digests=[DIGEST]) == [
        "table_b: committed 'stale', measured 'abc123'"]


def test_unclassified_and_conflict_owe_a_ruling():
    unclassified = ("table_u", "unclassified", "x", "tool.py")
    conflict = ("table_c", "conflict", "y", "tool.py")
    got = run(committed=[unclassified, conflict], rows=[unclassified, conflict])
    assert got == [
        "table_u: unclassified -- it owes a witness, a re-take or a ruling",
        "table_c: conflict -- it owes a witness, a re-take or a ruling",
    ]


def test_structure_and_freshness_findings_pass_through_in_order():
    got = run(committed=[ROW], rows=[ROW], struct=["s1", "s2"], fresh=["f1"])
    assert got == ["s1", "s2", "f1"]


def test_pass_through_precedes_row_findings():
    got = run(rows=[ROW], struct=["s1"], fresh=["f1"])
    assert got == ["s1", "f1", "table_a: no committed row for verdict 'reproduced'"]
