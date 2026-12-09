"""The denominator seven documents divide by, and the one moment it can be checked late.

[#117](https://github.com/aseeber/PyFiji/issues/117) is not about the ratchet's arithmetic,
which has worked every time: `samples_survey.TRACKED_BYTES` is re-measured against the
index and the suite goes red past `TRACKED_TOLERANCE`. It is about **when** that arithmetic
runs. `tracked_bytes()` reads the *index*, so a full green suite before `git add` and one
after it are not the same claim — and the pre-`git add` run is the one a session naturally
does. Six tickets ran the first and reported it as the second.

So the check moved to the only moment that cannot be early or late: `tools/tracked_size.py`
is a **pre-commit hook**, where the index is by construction the commit being made. Its
docstring is where the choice is argued; this file holds it to three promises.

  1. **It still measures.** One measurement, `samples_survey.tracked_bytes()`, not a second
     implementation that could disagree with the constant's own documented tense.
  2. **It still fails loudly and by name**, printing both figures and the percentage, which
     is the behaviour the six firings never had a problem with.
  3. **It is installed here**, because a mechanism nobody turned on is the note again.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import samples_survey as ss
import tracked_size as ts


def test_the_figure_seven_documents_divide_by_still_matches_the_index():
    """The ratchet itself — CONTEXT.md's **thirty-second** caution applied to the repo.

    Seven documents divided by *"a 5.8 MiB repository"* and none of them re-measured it, so
    when [#58](https://github.com/aseeber/PyFiji/issues/58) added 606.2 KiB of specimens the
    figure had already been wrong for three tickets and two *derived* multiples were wrong
    with it. Prose beside a number is not a trigger; this is.

    A tolerance rather than an equality, because the point is not the exact byte count — it
    is whether the arguments built on the figure still hold. Lived in
    `tests/test_cache_samples.py` until #117 gave the mechanism a home of its own.
    """
    measured = ss.tracked_bytes()
    if measured is None:
        pytest.skip("not a git checkout, so the tracked size cannot be measured")
    assert not ts.over_tolerance(measured), ts.report(measured)


def test_the_check_measures_through_the_constants_own_function():
    """One measurement, not two — the constant's tense is documented on `tracked_bytes`.

    `tracked_bytes` is `ls-files -s` plus `cat-file --batch-check` and refuses `ls-tree
    HEAD`, `git write-tree` and `du` for three separate reasons it records. A hook that
    re-derived the figure its own way could pass while the suite failed, which is the
    disagreement #117 exists to end rather than to relocate.
    """
    assert ts.measure is ss.tracked_bytes


def test_the_report_prints_both_figures_the_percentage_and_who_owes_what():
    """Loudly and by name — the half of the ratchet that was never the problem.

    The last clause is [#108](https://github.com/aseeber/PyFiji/issues/108)'s finding, which
    a hook makes easier to misread than the suite did: firing at `git commit` looks even more
    like an accusation of *this* commit. It is a cumulative band, so the commit it fires on
    owes a re-measurement and an attribution, not a defence.
    """
    text = ts.report(11_000_000, recorded=10_000_000)

    assert "11,000,000" in text and "10,000,000" in text
    assert "10.0%" in text
    assert "5.0%" in text, "the tolerance it crossed, not just the drift"
    assert "TRACKED_BYTES" in text, "the constant to update, by name"
    assert "crosses" in text.lower(), "the band is cumulative; say whose fault it is not"


def test_the_report_is_the_same_sentence_below_the_tolerance():
    """One message shape. A pane that says nothing until it fails cannot be run for the
    number, and the number is what a ticket that adds an asset actually wants."""
    text = ts.report(10_100_000, recorded=10_000_000)

    assert "1.0%" in text
    assert not ts.over_tolerance(10_100_000, recorded=10_000_000)


def test_the_check_pane_exits_nonzero_and_says_so_when_the_figure_has_drifted(
        capsys, monkeypatch):
    """What the hook does to a commit: refuse it, and print the report that fixes it.

    Monkeypatched rather than staged, because the alternative is a test that writes to the
    index it is measuring — the same objection `tracked_bytes` records against
    `git write-tree`.
    """
    measured = ss.tracked_bytes()
    if measured is None:
        pytest.skip("not a git checkout, so the tracked size cannot be measured")
    monkeypatch.setattr(ss, "TRACKED_BYTES", measured * 2)

    assert ts.pane_check() == 1
    out = capsys.readouterr().out
    assert str(measured) in out.replace(",", "")
    assert "50.0%" in out


def test_this_checkout_commits_through_the_hook():
    """A mechanism nobody turned on is the note again, so the suite asks.

    **This fails on a fresh clone, and that is the design.** `.git/` is not tracked, so the
    shim cannot arrive with the checkout; what can arrive is one test that names the single
    command that installs it. Six tickets prove a note asking for something *every commit*
    does not land; asking once per clone, from a red test, is a different bet.

    Byte-identical rather than merely present, because a shim from before the tool moved
    would run nothing and exit 0 — a hook that measured nothing must not look like one that
    agreed, which is `samples_survey.pane_check`'s own lesson about `0/36`.
    """
    path = ts.hook_path()
    if path is None:
        pytest.skip("not a git checkout, so there is no hooks directory")
    assert path.exists(), (
        "the tracked-size ratchet is not installed in this checkout — run "
        "`python tools/tracked_size.py --install-hook`. See that file for why #117 made "
        "this a hook rather than a seventh restatement of a note.")
    assert path.read_text(encoding="utf-8") == ts.HOOK_SOURCE, (
        f"{path} is not the shim this tool installs — run "
        f"`python tools/tracked_size.py --install-hook` to bring it up to date")


def test_the_shim_delegates_rather_than_carrying_the_check():
    """The one file git owns holds no arithmetic, so the ratchet stays reviewable.

    An untracked copy of the tolerance in `.git/hooks/` is a second source of truth that no
    diff would ever show. The shim finds the checkout, finds a Python, and hands over.
    """
    assert "tools/tracked_size.py" in ts.HOOK_SOURCE
    assert "--check" in ts.HOOK_SOURCE
    assert "TRACKED" not in ts.HOOK_SOURCE and "0.05" not in ts.HOOK_SOURCE


# ---------------------------------------------------------------------------
# #214: the `--check` seam, one planted fault per tag
#
# `check_clauses` grades a clause by whether its `bad.append(...)` RUNS while this module
# runs. Both numbers are arguments for `over_tolerance`'s own reason, so a drift can be
# planted without writing to the index this tool measures.
# ---------------------------------------------------------------------------

def test_findings_names_the_drift_when_the_figure_has_crossed_the_band():
    bad = ts.findings(11_000_000, recorded=10_000_000)
    assert [b.split(":")[0] for b in bad] == ["drift"]
    assert "10.0%" in bad[0] and "TRACKED_BYTES" in bad[0]


def test_findings_is_silent_inside_the_band():
    assert ts.findings(10_100_000, recorded=10_000_000) == []


def test_an_unmeasurable_tree_is_not_an_oversized_one():
    """`tracked_bytes` refuses to guess on a conflicted index, and a hook must not turn
    that refusal into a blocked commit."""
    assert ts.findings(None) == []
