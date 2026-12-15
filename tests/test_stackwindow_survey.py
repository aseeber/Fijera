"""`tools/stackwindow_survey.findings`: the committed reference is clean; one fault per tag."""
from __future__ import annotations

import pathlib
import shutil
import sys

import pytest
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import stackwindow_survey as sw

BOX = "playpause-box-fiji-12x17.png"
DISABLED = "stackband-disabled-fiji-1434x17.png"


def _tags(bad):
    return {b.split(":", 1)[0] for b in bad}


def _table():
    return dict(sw.geometry())


def _band_name(table):
    return sw.geo("band", "png", table)


def _redirect(tmp_path, overrides):
    """A `which` that serves `overrides` (name -> Path) and the committed files otherwise."""
    return lambda name: overrides.get(name, sw._which(name))


def _tweaked(tmp_path, name, *, row=0, col=0):
    """A copy of committed PNG `name` with one pixel inverted."""
    img = Image.open(sw._which(name)).convert("RGB")
    r, g, b = img.getpixel((col, row))
    img.putpixel((col, row), (255 - r, 255 - g, 255 - b))
    out = tmp_path / name
    img.save(out)
    return out


def test_live_reference_is_clean():
    assert sw.findings() == []


def test_band():
    t = _table()
    t[("real17", "sliderHeight field")] = "999"
    assert "band" in _tags(sw.findings(table=t))


def test_frame():
    t = _table()
    x, y, w, h = sw.bounds(sw.geo("real17", "window bounds", t))
    t[("real17", "window bounds")] = f"{x},{y} {w}x{h + 1}"
    assert "frame" in _tags(sw.findings(table=t))


def test_icon_missing(tmp_path):
    which = _redirect(tmp_path, {"sliderletter-c-fiji-12x14.png": tmp_path / "gone.png"})
    assert "icon-missing" in _tags(sw.findings(which=which))


def test_icon_md5():
    t = _table()
    t[("icon letter c", "argb md5")] = "0" * 32
    assert "icon-md5" in _tags(sw.findings(table=t))


def test_icon_bg():
    t = _table()
    t[("real17", "zSelector icon background")] = "java.awt.SystemColor[i=17]"
    assert "icon-bg" in _tags(sw.findings(table=t))


def test_icon_box(tmp_path):
    out = _tweaked(tmp_path, BOX, row=16)
    assert "icon-box" in _tags(sw.findings(which=_redirect(tmp_path, {BOX: out})))


def test_capture_missing():
    t = _table()
    t[("band", "png")] = "no-such-band.png"
    bad = sw.findings(table=t)
    assert "capture-missing" in _tags(bad)


def test_capture(tmp_path):
    t = _table()
    name = _band_name(t)
    out = _tweaked(tmp_path, name)
    assert "capture" in _tags(sw.findings(table=t, which=_redirect(tmp_path, {name: out})))


def test_disabled_missing(tmp_path):
    which = _redirect(tmp_path, {DISABLED: tmp_path / "gone.png"})
    assert "disabled-missing" in _tags(sw.findings(which=which))


def test_disabled_same(tmp_path):
    t = _table()
    same = tmp_path / DISABLED
    shutil.copy(sw._which(_band_name(t)), same)
    assert "disabled-same" in _tags(sw.findings(table=t, which=_redirect(tmp_path, {DISABLED: same})))


def test_menu_order():
    rows = [{"idx": "1", "kind": "item", "label": "Fiji's", "props_value": ""},
            {"idx": "2", "kind": "item", "label": "ij1's", "props_value": "p"}]
    assert "menu-order" in _tags(sw.findings(menu_rows=rows))


def test_dialog_empty():
    assert "dialog-empty" in _tags(sw.findings(dialogs={}))


@pytest.mark.parametrize("anchor", [5])
def test_anchor(anchor):
    row = {"idx": "1", "class": "java.awt.Label", "gbc": f"anchor={anchor}", "text": "x"}
    got = sw.findings(dialogs={"zprojection": [row], "importsequence": [row]})
    assert "anchor" in _tags(got)
