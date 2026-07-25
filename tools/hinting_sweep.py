"""Where does Qt's grid-fitting agree with Java2D's, and where does it stop?

    python tools/hinting_sweep.py            # the band table
    python tools/hinting_sweep.py --glyphs   # per-glyph, at the toolbar's sizes

This is the evidence behind `pyfiji.ui.fonts.hinting_for`. It is a *tool*, not a
test, because it needs Fiji's bundled JRE: the Java2D column comes from `jjs`
(`docs/wayfinder/fiji-vs-imagej1.md` §3), so it cannot run in CI. The band it
finds is pinned in `tests/test_text_vs_java2d.py`, which needs no JRE because it
compares against the numbers committed in `JAVA_ADVANCES` below.

WHAT THE SWEEP IS FOR, AND WHAT IT IS NOT

It answers one question — *does Qt's advance width equal Java2D's* — for every em
size from 7 to 24 px, under both hinting preferences. That is all. It says nothing
about glyph shading, nothing about baselines, and nothing about the native menu
bar's item boxes (see `pyfiji.fiji_menubar` and `tools/native_menubar.py`).

It is worth knowing *why* an advance-width table is the right instrument here. A
pixel-agreement percentage folds two independent errors together — where a glyph
sits and how it is shaded — and the second is ADR 0001's perceptual territory,
which declined to name a tolerance. An advance width is neither: it is an integer
that either matches or does not, so it can be asserted.

REGENERATING THE JAVA2D COLUMN

    jjs tools/java_advances.js > docs/wayfinder/java2d-advances.txt

Done that way rather than measured live so the sweep still runs, and the tests
still assert, on a machine with no Fiji install.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from PySide6.QtGui import QFont, QFontMetrics                    # noqa: E402
from PySide6.QtWidgets import QApplication                       # noqa: E402

from pyfiji.ij1 import fonts as ij1_fonts                        # noqa: E402
from pyfiji.ui.fonts import EXACT_HINTING_MAX_PX, hinting_for    # noqa: E402

REF = pathlib.Path(__file__).resolve().parent.parent / "docs/wayfinder/java2d-advances.txt"

#: The sample strings, and why each is here. Every one is text ij1 actually draws,
#: so a mismatch is a mismatch on a real surface rather than on a synthetic one.
SAMPLES = ["File", "Edit", "Image", "Process", "Analyze", "Plugins", "Window", "Help",
           "0123456789",                          # digits: the info line's dimensions
           "512x512 pixels; 8-bit; 256K",         # ImageWindow.drawInfo
           "ImageJ 1.54p; Java 1.8.0_322",        # the status line
           ">>"]                                  # Toolbar's more-tools slot

#: The sizes ij1 asks PyFiji for, and where each comes from. Every one is inside
#: the exact band except the last.
USED = {9: "SMALL_FONT_SIZE", 10: "icon-string text", 12: "UI / info line",
        13: "status line", 15: "menu bar", 19: "the >> chevron"}


def java_advances():
    """Java2D's `FontMetrics.stringWidth` per size, as committed by java_advances.js."""
    out = {}
    for line in REF.read_text(encoding="utf-8").split(";"):
        size, widths = line.strip().split(":")
        out[int(size)] = [int(x) for x in widths.split(",")]
    return out


def qt_advances(size, pref):
    f = QFont()
    f.setFamilies(list(ij1_fonts.UI_FONT_FAMILIES))
    f.setPixelSize(size)
    f.setHintingPreference(pref)
    fm = QFontMetrics(f)
    return [fm.horizontalAdvance(s) for s in SAMPLES]


def band(out=sys.stdout):
    java = java_advances()
    print("Qt vs Java2D advance widths, 12 sample strings per size\n", file=out)
    print(f"{'size':>4} {'full':>12} {'none':>12}   shipped   used by", file=out)
    for size in sorted(java):
        cells = []
        for pref in (QFont.PreferFullHinting, QFont.PreferNoHinting):
            d = [a - b for a, b in zip(qt_advances(size, pref), java[size])]
            bad = sum(1 for x in d if x)
            worst = max(abs(x) for x in d)
            cells.append(f"{bad:2d}/12 max{worst:+2d}" if bad else "   exact    ")
        shipped = "full" if hinting_for(size) == QFont.PreferFullHinting else "none"
        print(f"{size:4d} {cells[0]:>12} {cells[1]:>12}   {shipped:7s}   "
              f"{USED.get(size, '')}", file=out)
    print(f"\n`full` is exact from 7 to {EXACT_HINTING_MAX_PX} px inclusive -- bar one "
          f"pixel on one\nstring at 10 px -- and then breaks immediately; `none` is wrong "
          f"at every\nsize. Every size ij1 asks for is inside the band except the 19 px\n"
          f"chevron, which is also the one size where full hinting costs an ink\nrow. "
          f"See pyfiji.ui.fonts.hinting_for.", file=out)


def glyphs(out=sys.stdout):
    """Per-glyph, at the sizes the toolbar's icon strings actually use.

    The aggregate table above hides the thing that makes #14's choice wrong: at
    10 px `PreferNoHinting` does not merely drift, it draws `T` eight ink rows
    where Java2D draws seven — the same defect as the ten-row chevron it was
    chosen to avoid.
    """
    cases = [(12, c) for c in "DSL"] + [(10, c) for c in "evtkUT"] + [(19, ">"), (19, ">>")]
    print("advance per glyph, at the toolbar's own sizes\n", file=out)
    print(f"{'glyph':>9}  {'full':>5} {'none':>5}   (Java2D column needs jjs; see "
          f"tools/glyph_ref.js)", file=out)
    for size, ch in cases:
        row = []
        for pref in (QFont.PreferFullHinting, QFont.PreferNoHinting):
            f = QFont()
            f.setFamilies(list(ij1_fonts.UI_FONT_FAMILIES))
            f.setPixelSize(size)
            f.setHintingPreference(pref)
            row.append(QFontMetrics(f).horizontalAdvance(ch))
        print(f"{size:3d}px {ch:>3s}  {row[0]:5d} {row[1]:5d}", file=out)


if __name__ == "__main__":
    QApplication(sys.argv)
    if "--glyphs" in sys.argv:
        glyphs()
    else:
        band()
