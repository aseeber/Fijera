"""The pair `tools/cell_reproducibility.py` was written without (#214).

`check_clauses` answers one question about a check clause: *did this append RUN while the
tool's own test module ran?* With no `tests/test_<tool>.py` beside it there is nothing to
run, so this tool's six clauses had returned **no verdict, ever** -- which is exactly what
a seam buys without a pair, and the reason `NO_TEST_MODULE` named it rather than counting it.

Every test below plants a fault only one tag catches. `findings()` takes its census as an
argument and reads `audit()`, `CENSUS` and `CLASSES` through the module, so a plant needs
neither a committed table to edit nor a second run of the harness: the committed
`cell-reproducibility.tsv` is silent, which is what makes a planted fault readable at all.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import cell_reproducibility


def _entry(label="Row", reproduces="no", klass="the network", digest="d"):
    return {"label": label, "reproduces": reproduces,
            "class_of_difference": klass, "run_one_digest": digest}


def _audit(differs=(), agrees=(), unknown=()):
    def verdict(census=None, two=None):
        return list(differs), list(agrees), list(unknown)
    return verdict


def test_the_committed_census_still_holds_against_the_committed_reference():
    """The ratchet itself, and the baseline every plant below is read against."""
    assert cell_reproducibility.findings() == []


def test_findings_names_a_census_row_the_reference_does_not_hold(monkeypatch):
    monkeypatch.setattr(cell_reproducibility, "audit", _audit(unknown=["Nowhere"]))
    monkeypatch.setattr(cell_reproducibility, "CENSUS", {})
    monkeypatch.setattr(cell_reproducibility, "CLASSES", {})

    bad = cell_reproducibility.findings([])

    assert [b.split(":")[0] for b in bad] == ["MISSING ROW"]
    assert "Nowhere" in bad[0]


def test_findings_names_a_cause_the_two_runs_now_agree_on(monkeypatch):
    """A pin that falls is a finding too: an unread entry is how a debt stops being one."""
    monkeypatch.setattr(cell_reproducibility, "audit", _audit())
    monkeypatch.setattr(cell_reproducibility, "CENSUS", {"Add Noise": "the desktop"})
    monkeypatch.setattr(cell_reproducibility, "CLASSES", {"the desktop": "x"})

    bad = cell_reproducibility.findings([])

    assert [b.split(":")[0] for b in bad] == ["NOW REPRODUCES"]
    assert "Add Noise" in bad[0]


def test_findings_names_a_row_recorded_on_the_wrong_side_of_the_reference(monkeypatch):
    entry = _entry(reproduces="yes", klass="-")
    monkeypatch.setattr(cell_reproducibility, "audit", _audit(differs=[entry]))
    monkeypatch.setattr(cell_reproducibility, "CENSUS", {})
    monkeypatch.setattr(cell_reproducibility, "CLASSES", {})

    bad = cell_reproducibility.findings([entry])

    assert [b.split(":")[0] for b in bad] == ["MOVED"]
    assert "recorded as reproducing" in bad[0]


def test_findings_names_a_reproducing_row_that_still_carries_a_difference(monkeypatch):
    entry = _entry(reproduces="yes", klass="the network")
    monkeypatch.setattr(cell_reproducibility, "audit", _audit(agrees=[entry]))
    monkeypatch.setattr(cell_reproducibility, "CENSUS", {})
    monkeypatch.setattr(cell_reproducibility, "CLASSES", {})

    bad = cell_reproducibility.findings([entry])

    assert len(bad) == 1
    assert "reproduces and still carries a class of difference" in bad[0]


def test_findings_names_a_differing_row_whose_class_is_not_in_classes(monkeypatch):
    """*The census is a subset of itself* otherwise: a difference nobody named."""
    entry = _entry(reproduces="no", klass="something nobody named")
    monkeypatch.setattr(cell_reproducibility, "audit", _audit(differs=[entry]))
    monkeypatch.setattr(cell_reproducibility, "CENSUS", {})
    monkeypatch.setattr(cell_reproducibility, "CLASSES", {})

    bad = cell_reproducibility.findings([entry])

    assert [b.split(":")[0] for b in bad] == ["UNCLASSIFIED"]
    assert "something nobody named" in bad[0]


def test_findings_names_a_class_no_row_claims(monkeypatch):
    monkeypatch.setattr(cell_reproducibility, "audit", _audit())
    monkeypatch.setattr(cell_reproducibility, "CENSUS", {})
    monkeypatch.setattr(cell_reproducibility, "CLASSES", {"a cause nothing causes": "x"})

    bad = cell_reproducibility.findings([])

    assert [b.split(":")[0] for b in bad] == ["DEAD CLASS"]
    assert "a cause nothing causes" in bad[0]
