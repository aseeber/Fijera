"""`command_survey.findings` over synthetic rows: offline, no Qt, no prefs, no Fiji install."""
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import command_survey as cs


class Built:
    pass


class Unbuilt:
    pass


@pytest.fixture
def world(monkeypatch):
    monkeypatch.setattr(cs, "is_built", lambda f, l: f is Built)
    ours = [{"path": p, "command": c, "registered": True}
            for p, c in (("M > A", "A"), ("M > B", "B"), ("M > C", "C"))]
    commands = {"A": (Built, ""), "B": (Unbuilt, ""), "Z": (Built, "")}
    figures = cs.headline(ours, commands, {"M > A", "M > B"})
    return figures, ours, commands


def _tags(world, figures=None, orphans=frozenset({"Z"}), **kw):
    base, ours, commands = world
    out = cs.findings(figures or base, ours, commands, set(orphans), **kw)
    return out, {f.split(":", 1)[0] for f in out}


def test_clean(world):
    assert _tags(world, unshown_ratchet=0)[0] == []


@pytest.mark.parametrize("key", ["runs", "registered", "unshown"])
def test_figure_clause_fires_alone(world, key):
    figures = dict(world[0])
    figures[key] += 1
    assert _tags(world, figures, unshown_ratchet=0)[1] == {key}


def test_orphans_fires_alone(world):
    assert _tags(world, orphans={"Q"}, unshown_ratchet=1)[1] == {"orphans"}


def test_ahead_over(world):
    out, tags = _tags(world, orphans=set(), unshown_ratchet=0)
    assert tags == {"ahead"} and "a command nobody can click" in out[0]


def test_ahead_under(world):
    out, tags = _tags(world, unshown_ratchet=2)
    assert tags == {"ahead"} and "good news" in out[0]


def test_import_does_not_pull_in_qt():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import command_survey; "
            "sys.exit('PySide6' in sys.modules)")
    assert subprocess.run([sys.executable, "-c", code, str(TOOLS)]).returncode == 0
