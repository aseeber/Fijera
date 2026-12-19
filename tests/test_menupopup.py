"""Offline clause-coverage tests for `tools/menupopup.py` (`check_clauses` seam)."""
from __future__ import annotations

import pathlib
import sys

import numpy as np

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tools"))

import menupopup as mp

from pyfiji import fiji_menubar


def _tags(issues: list[str]) -> set[str]:
    return {item.split(":", 1)[0] for item in issues}


def _clean_arrays() -> tuple[np.ndarray, tuple[int, int], np.ndarray, np.ndarray]:
    """Synthetic arrays matching all three check-mark clauses with zero disk I/O."""
    bg = np.array(fiji_menubar.POPUP_BACKGROUND, dtype=np.uint8)
    origin = (fiji_menubar.POPUP_CLIENT_INSET,) * 2
    ref_origin = (mp.REFERENCE_MARGIN + fiji_menubar.POPUP_CLIENT_INSET,) * 2
    last_end = mp.reference_rows(len(mp.REFERENCE_ITEMS)) + fiji_menubar.POPUP_ITEM_H
    w = fiji_menubar.POPUP_CHECK_GUTTER + 2
    ref = np.broadcast_to(bg, (ref_origin[0] + last_end, ref_origin[1] + w, 3)).copy()
    mine = np.broadcast_to(bg, (origin[0] + last_end, origin[1] + w, 3)).copy()
    disabled = np.broadcast_to(bg, (origin[0] + last_end, origin[1] + w, 3)).copy()

    # Stamp a matching glyph count of GRAY_TEXT pixels into the disabled checked item gutter.
    glyph = sum(row.count("#") for row in fiji_menubar.POPUP_CHECK_GLYPH)
    y0 = origin[0] + mp.reference_rows(mp.REFERENCE_ITEMS.index("a disabled item"))
    gray = np.array(fiji_menubar.GRAY_TEXT, dtype=np.uint8)
    for k in range(glyph):
        r, c = divmod(k, fiji_menubar.POPUP_CHECK_GUTTER)
        disabled[y0 + r, origin[1] + c] = gray
    return ref, ref_origin, mine, disabled


def test_live_reference_findings_clean_and_check_exits_zero(monkeypatch, capsys) -> None:
    monkeypatch.chdir(REPO_ROOT)
    assert mp.findings() == []
    assert mp.check() == 0
    assert capsys.readouterr().out == ""


def test_synthetic_clean_arrays_have_zero_findings() -> None:
    ref, ref_origin, mine, disabled = _clean_arrays()
    assert mp.findings(reference=ref, ref_origin=ref_origin, mine=mine, disabled=disabled) == []


def test_missing_reference_clause_fires_alone() -> None:
    issues = mp.findings(reference=None)
    assert _tags(issues) == {"missing-reference"}


def test_checked_gutter_clause_fires_alone() -> None:
    ref, ref_origin, mine, disabled = _clean_arrays()
    y = ref_origin[0] + mp.reference_rows(mp.REFERENCE_ITEMS.index("16-bit"))
    ref[y, ref_origin[1]] = (0, 0, 0)
    issues = mp.findings(reference=ref, ref_origin=ref_origin, mine=mine, disabled=disabled)
    assert _tags(issues) == {"checked-gutter"}


def test_unchecked_gutter_clause_fires_alone() -> None:
    ref, ref_origin, mine, disabled = _clean_arrays()
    y = ref_origin[0] + mp.reference_rows(mp.REFERENCE_ITEMS.index("32-bit"))
    ref[y, ref_origin[1]] = (0, 0, 0)
    issues = mp.findings(reference=ref, ref_origin=ref_origin, mine=mine, disabled=disabled)
    assert _tags(issues) == {"unchecked-gutter"}


def test_disabled_glyph_clause_fires_alone_for_wrong_color_or_count() -> None:
    ref, ref_origin, mine, disabled = _clean_arrays()
    origin = (fiji_menubar.POPUP_CLIENT_INSET,) * 2
    y0 = origin[0] + mp.reference_rows(mp.REFERENCE_ITEMS.index("a disabled item"))

    wrong_color = disabled.copy()
    wrong_color[y0, origin[1]] = (255, 0, 0)
    issues = mp.findings(reference=ref, ref_origin=ref_origin, mine=mine, disabled=wrong_color)
    assert _tags(issues) == {"disabled-glyph"}

    wrong_count = disabled.copy()
    wrong_count[y0, origin[1]] = np.array(fiji_menubar.POPUP_BACKGROUND, dtype=np.uint8)
    issues = mp.findings(reference=ref, ref_origin=ref_origin, mine=mine, disabled=wrong_count)
    assert _tags(issues) == {"disabled-glyph"}


def test_check_returns_one_when_findings_nonempty(monkeypatch, capsys) -> None:
    monkeypatch.setattr(mp, "findings", lambda: ["checked-gutter: synthetic"])
    assert mp.check() == 1
    assert "checked-gutter: synthetic" in capsys.readouterr().out
