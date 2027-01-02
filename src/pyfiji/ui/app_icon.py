"""NOT A TRANSCRIPTION — program icon builder rendering Fijera's geometric logo (`docs/images/logo.svg`) with QPainter.

Uses only `PySide6.QtGui` (`QPainter`, `QPixmap`, `QIcon`) so the desktop application
keeps its ADR 0004 `PySide6-Essentials`-only dependency footprint without requiring
`PySide6-Addons` / `QtSvg`.
"""
from __future__ import annotations

import functools

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

#: Exact geometry and brand hex tokens from `docs/images/logo.svg` (128x128 viewBox).
_LOGO_BLUE = (0x2E, 0x7D, 0xB5)
_LOGO_AMBER = (0xF2, 0xA9, 0x00)
_LOGO_BG = (0x16, 0x1E, 0x2B)
_RECTS_128 = (
    (9, 9, 14, 14),
    (9, 105, 14, 14),
    (105, 9, 14, 14),
    (105, 105, 14, 14),
    (33, 13, 14, 6),
    (13, 33, 6, 14),
    (57, 13, 14, 6),
    (13, 57, 6, 14),
    (81, 13, 14, 6),
    (13, 81, 6, 14),
    (33, 109, 14, 6),
    (109, 33, 6, 14),
    (57, 109, 14, 6),
    (109, 57, 6, 14),
    (81, 109, 14, 6),
    (109, 81, 6, 14),
)
_ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_fijera_pixmap(size: int) -> QPixmap:
    """Render Fijera's logo at ``size x size`` physical pixels onto a rounded dark badge."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    qp = QPainter(pix)
    try:
        qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        scale = size / 128.0
        qp.scale(scale, scale)
        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(QColor(*_LOGO_BG))
        qp.drawRoundedRect(QRectF(2.0, 2.0, 124.0, 124.0), 22.0, 22.0)

        qp.setBrush(QColor(*_LOGO_BLUE))
        for x, y, w, h in _RECTS_128:
            qp.drawRect(QRectF(x, y, w, h))

        qp.setBrush(Qt.BrushStyle.NoBrush)
        qp.setPen(QPen(QColor(*_LOGO_AMBER), 3.5))
        qp.drawEllipse(QRectF(64.0 - 27.0, 64.0 - 27.0, 54.0, 54.0))

        qp.setPen(Qt.PenStyle.NoPen)
        qp.setBrush(QColor(*_LOGO_AMBER))
        qp.drawEllipse(QRectF(64.0 - 17.0, 64.0 - 17.0, 34.0, 34.0))
    finally:
        qp.end()
    return pix


@functools.lru_cache(maxsize=1)
def fijera_icon() -> QIcon:
    """Return a cached multi-resolution `QIcon` for Fijera's windows and taskbar."""
    icon = QIcon()
    for size in _ICON_SIZES:
        icon.addPixmap(render_fijera_pixmap(size))
    return icon
