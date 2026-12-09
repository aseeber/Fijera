"""The pair `tools/ij_fixture.py` was written without (#214).

`check_clauses` answers one question about a check clause: *did this append RUN while the
tool's own test module ran?* With no `tests/test_<tool>.py` beside it there is nothing to
run, so this tool's one enumerable clause -- the manifest one; the other three complaints
are list comprehensions rather than appends and the AST reading does not see them -- had
returned **no verdict, ever**.

The clause is planted through `read_manifest`, which is the tool's own seam between the
tree and the committed digest table. Writing a wrong manifest to disk would be the other
way, and it is the one `tracked_size` records an objection to: a test that edits the asset
it is measuring.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import ij_fixture


def test_the_committed_fixture_install_is_what_the_tool_writes():
    """`--check` rebuilding the tree and comparing digests is a proof of provenance."""
    assert ij_fixture.check() == []


def test_check_names_a_manifest_that_does_not_match_the_tree(monkeypatch):
    monkeypatch.setattr(ij_fixture, "read_manifest", lambda: [("moved", 0, "0" * 64)])

    bad = ij_fixture.check()

    assert len(bad) == 1
    assert bad[0].startswith(ij_fixture.MANIFEST.name)
    assert "does not match the tree" in bad[0]


def test_check_names_a_file_the_tree_is_missing(monkeypatch):
    want = ij_fixture.tree()
    absent = sorted(want)[0]
    got = {p: b for p, b in ij_fixture.read_tree().items() if p != absent}
    monkeypatch.setattr(ij_fixture, "read_tree", lambda: got)

    bad = ij_fixture.check()

    assert f"{absent}: absent" in bad


def test_check_names_bytes_this_tool_did_not_write(monkeypatch):
    got = dict(ij_fixture.read_tree())
    got["Fiji.app/plugins/somebody_elses.jar"] = b"PK\x03\x04"
    monkeypatch.setattr(ij_fixture, "read_tree", lambda: got)

    bad = ij_fixture.check()

    assert any("third-party bytes?" in line for line in bad)


def test_check_names_a_file_whose_bytes_moved(monkeypatch):
    got = dict(ij_fixture.read_tree())
    moved = sorted(got)[0]
    got[moved] = got[moved] + b"\x00"
    monkeypatch.setattr(ij_fixture, "read_tree", lambda: got)

    bad = ij_fixture.check()

    assert any(line.startswith(f"{moved}: ") and "bytes, want" in line for line in bad)
