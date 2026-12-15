"""`tools/canvas_pixels_survey.py`'s `findings()` seam: clean panes say nothing, each fault a tag."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import canvas_pixels_survey as cps


def _ok(report):
    report.ok("fine")


def _bad(report):
    report.fail("planted")


def _clean():
    return {name: _ok for name in cps.panes()}


def test_seven_panes():
    assert list(cps.panes()) == ["env", "rgb", "float", "big", "sweep", "nan", "cast"]


def test_clean_panes_say_nothing():
    assert cps.findings(_clean()) == []


def test_live_tree_is_clean():
    assert cps.findings() == []


def test_each_pane_has_its_own_tag():
    for name in cps.panes():
        planted = _clean()
        planted[name] = _bad
        got = cps.findings(planted)
        assert len(got) == 1 and got[0].startswith(f"{name}: ") and "1 " in got[0]
