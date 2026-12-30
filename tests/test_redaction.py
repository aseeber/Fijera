"""Nothing in this repo names anybody's machine.

`docs/agents/measuring.md` has always said every committed artifact is grepped for
absolute paths and the team's own folder names. For four tickets that grep was a fresh
script in whichever session was committing a reference, run over the TSVs that session
had just generated — so ten committed source files and five committed references carried
an absolute path under one teammate's home directory and were never looked at.
`tools/redaction_sweep.py` is that grep, promoted to a tracked tool over `git ls-files`;
this is the gate that runs it.

THREE TIERS, AND THE MIDDLE ONE IS THE POINT
============================================
1. **The tree is clean** — the assertion the ticket exists for.
2. **The instrument works** — every pattern is fired at a planted line. A sweep whose
   patterns match nothing passes tier 1 for the wrong reason, and that is the failure
   mode a redaction check actually has: it is green on the day it is written and green
   forever after because the regex was subtly wrong. measuring.md, on a reference asset
   nobody diffs against.
3. **Nothing dropped out of the walk** — `tools/slice_reference.js` holds a NUL byte, so
   `grep -I` called it binary and skipped it, and the leak it held was invisible to
   every grep ever run here. A file the sweep cannot read must be named, not silently
   omitted.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import redaction_sweep as rs

REPO = pathlib.Path(__file__).resolve().parent.parent


# ------------------------------------------------- 1. the tree is clean
def test_nothing_forbidden_is_committed():
    """Every tracked text file, against every forbidden pattern.

    The message names file, line and pattern, because "the redaction sweep failed" sends
    the next person to read this test instead of to the leak.
    """
    hits, _unread, checked = rs.sweep()
    assert checked > 100, f"only {checked} files swept — is `git ls-files` working?"
    assert not hits, "committed content names somebody's machine:\n" + "\n".join(
        f"  {p.relative_to(REPO).as_posix()}:{n}  [{term}]  {line.strip()[:100]}"
        for p, n, term, line in hits)


# ------------------------------------------------- 2. the instrument works
#: Every specimen here is assembled from halves, for the same reason
#: `redaction_sweep` assembles its patterns from halves: so this file is sweepable by
#: the rules it is testing. Written out longhand instead, tier 2's fixtures would fail
#: tier 1 — which is what the first version of this file did, and it is the cheapest
#: possible demonstration that the sweep covers new files and not only committed ones.
_HOME_BACK = "C:" + chr(92) + "Users" + chr(92) + "someone"
_HOME_FWD = "C:/" + "Users" + "/someone"

PLANTED = {
    "home directory": _HOME_BACK + chr(92) + "x",
    "account name": "the stub was ImageJ-" + "And" + "rew" + "-7.stub",
    "user folder": "it lives in one teammate's " + "Down" + "loads",
}


@pytest.mark.parametrize("term", sorted(PLANTED))
def test_each_pattern_catches_a_planted_line(term, tmp_path):
    """The regex fires. Named per pattern, so a dead one says which."""
    planted = tmp_path / "planted.py"
    planted.write_text(PLANTED[term] + "\n", encoding="utf-8")
    hits, _unread, checked = rs.sweep([planted])
    assert checked == 1
    assert [h[2] for h in hits] == [term], (
        f"the {term!r} pattern did not fire on {PLANTED[term]!r}")


def test_a_forward_slash_home_directory_is_caught_too():
    """Both slash spellings, because the leak used both.

    Five of the ten files wrote it with forward slashes and five with backslashes — the
    Nashorn generators one way, `convert_survey`'s raw string the other. A pattern that
    caught one spelling would have cleaned five files and certified the rest.
    """
    for spelling in (_HOME_FWD + "/f.tif", _HOME_BACK + chr(92) + "x"):
        assert any(p.search(spelling) for _t, p, _w in rs.FORBIDDEN), spelling


def test_the_sweep_does_not_exempt_itself_or_anything_else():
    """No allowlist, and the sweep is in its own surface.

    The one exemption anybody would reach for first is the sweep's own file, since it
    has to contain the terms to search for them. It does not need one: the terms are
    assembled from halves. An exemption there would hide a leak in the file nobody else
    checks, and an exemption table anywhere is where the next leak lands.
    """
    swept = set(rs.tracked())
    assert REPO / "tools" / "redaction_sweep.py" in swept
    assert REPO / "tests" / "test_redaction.py" in swept
    assert not hasattr(rs, "ALLOWED") and not hasattr(rs, "EXEMPT")


def test_lowercase_downloads_is_not_a_hit_because_ij1_has_that_key():
    """`IJ.getDir("downloads")` is ij1's own API, in nine files that discuss it.

    Measured, not assumed: a case-insensitive first draft reported eleven false hits
    across `src/`, `tests/` and `tools/`, which is how the case-sensitivity became a
    decision instead of an oversight.
    """
    hits, _u, _c = rs.sweep([REPO / "src" / "pyfiji" / "ij1" / "ij.py"])
    assert not hits
    assert any(p.search("Down" + "loads") for _t, p, _w in rs.FORBIDDEN)
    assert not any(p.search('IJ.getDir("downloads")') for _t, p, _w in rs.FORBIDDEN)


def test_the_fiji_install_and_the_repo_are_not_hits():
    """Both are documented facts about the target, and neither is anybody's home.

    `C:\\Utility\\Fiji.app` is in measuring.md's first paragraph and `F:/PyFiji` is
    hardcoded in every Nashorn generator on purpose — Fiji runs a script with its own
    install directory as the working directory. A sweep that flagged them would be
    switched off within a ticket.
    """
    for benign in ("C:" + chr(92) + "Utility" + chr(92) + "Fiji.app",
                   "F:/PyFiji/build/cef/w/o.tif",
                   "http://imagej.net/images/blobs.gif"):
        assert not any(p.search(benign) for _t, p, _w in rs.FORBIDDEN), benign


# ------------------------------------------------- 3. nothing dropped out
def test_every_tracked_text_file_was_actually_read():
    """A file the sweep cannot decode is a file it cannot certify.

    This is the regression that hid the tenth leak: `grep -I` reports
    `Binary file tools/slice_reference.js matches` and moves on, because that file
    carries a NUL among its PNM header specimens. Reading in Python catches it; this
    asserts that nothing has quietly rejoined the unread set.
    """
    _hits, unread, _checked = rs.sweep()
    assert not unread, "not swept, so not certified:\n" + "\n".join(
        f"  {p.relative_to(REPO).as_posix()}" for p in unread)


def test_the_file_that_grep_skips_is_swept_and_clean():
    """Named, not just covered by the count above, because it is the whole lesson."""
    target = REPO / "tools" / "slice_reference.js"
    assert 0 in target.read_bytes(), "the NUL is gone; this test no longer guards it"
    hits, unread, checked = rs.sweep([target])
    assert (checked, unread, hits) == (1, [], [])


def test_powershell_scripts_are_swept_and_caught(tmp_path):
    """`.ps1` scripts are in the swept surface so comments cannot hide home paths."""
    clean = tmp_path / "clean.ps1"
    clean.write_text("# clean script\nWrite-Host 'ok'\n", encoding="utf-8")
    assert rs.is_text(clean)
    hits, unread, checked = rs.sweep([clean])
    assert (checked, unread, hits) == (1, [], [])

    planted = tmp_path / "planted.ps1"
    planted.write_text("# " + _HOME_BACK + chr(92) + "Documents\n", encoding="utf-8")
    p_hits, _u, p_checked = rs.sweep([planted])
    assert p_checked == 1
    assert [h[2] for h in p_hits] == ["home directory"]


def test_one_line_with_two_forbidden_patterns_yields_both_hits_in_order(tmp_path):
    """The combined prefilter must not collapse a line carrying two terms into one."""
    f = tmp_path / "both.py"
    f.write_text(PLANTED["account name"] + " " + PLANTED["user folder"] + "\r\nclean\n",
                 encoding="utf-8")
    hits, _unread, checked = rs.sweep([f])
    assert checked == 1
    assert [(h[1], h[2]) for h in hits] == [(1, "account name"), (1, "user folder")]


@pytest.mark.parametrize("suffix", [".cff", ".nf", ".sbatch", ".def", ".src"])
def test_hpc_citation_and_template_suffixes_are_swept_and_caught(suffix, tmp_path):
    """Citation, HPC workflow, container def, and plugin template suffixes are swept."""
    clean = tmp_path / f"clean{suffix}"
    clean.write_text("# clean file\nvalue = 1\n", encoding="utf-8")
    assert rs.is_text(clean)
    assert rs.sweep([clean]) == ([], [], 1)

    planted = tmp_path / f"planted{suffix}"
    planted.write_text("# " + _HOME_BACK + chr(92) + "project\n", encoding="utf-8")
    hits, unread, checked = rs.sweep([planted])
    assert (unread, checked) == ([], 1)
    assert [h[2] for h in hits] == ["home directory"]


def test_sweep_respects_a_replaced_forbidden_including_flagged_patterns(
        tmp_path, monkeypatch):
    """A monkeypatched FORBIDDEN is honoured; a re.I flag is not dropped by the prefilter."""
    import re
    f = tmp_path / "x.txt"
    f.write_text("Alpha\nbeta\n", encoding="utf-8")
    monkeypatch.setattr(rs, "FORBIDDEN", (("plain", re.compile("beta"), "w"),))
    assert [(h[1], h[2]) for h in rs.sweep([f])[0]] == [(2, "plain")]
    monkeypatch.setattr(rs, "FORBIDDEN", (("fold", re.compile("alpha", re.I), "w"),))
    assert [(h[1], h[2]) for h in rs.sweep([f])[0]] == [(1, "fold")]
    monkeypatch.setattr(rs, "FORBIDDEN", ())
    assert rs.sweep([f]) == ([], [], 1)
