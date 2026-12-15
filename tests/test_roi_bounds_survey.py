"""`tools/roi_bounds_survey.py`'s `findings()` seam: clean panes say nothing, each fault a tag."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import roi_bounds_survey as rbs


def _ok(report):
    report.ok("fine")


def _bad(report):
    report.fail("planted")


def _clean():
    return {name: _ok for name in rbs.panes()}


def test_clean_panes_say_nothing():
    assert rbs.findings(_clean()) == []


def test_live_tree_is_clean():
    assert rbs.findings() == []


def test_each_pane_has_its_own_tag():
    for name in rbs.panes():
        planted = _clean()
        planted[name] = _bad
        got = rbs.findings(planted)
        assert len(got) == 1 and got[0].startswith(f"{name}: ") and "1 " in got[0]
