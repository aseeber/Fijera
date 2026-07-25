"""TRANSCRIPTION — ij/gui/ProgressBar.java, bottom-right of the main window."""

from pyfiji.ij1.imagej import BACKGROUND
from pyfiji.painter import Painter

PROGRESS_W, PROGRESS_H = 120, 20    # ProgressBar.java:14-15

# ProgressBar.java:23-24 and the two bevel colours derived from ImageJ's
# #EDEDED: darker() -> #A5A5A5, brighter() saturates to white.
PB_FILL = (204, 204, 255)           # ProgressBar.java:24 — new Color(204,204,255)
PB_BEVEL_DARK = (165, 165, 165)
PB_BEVEL_LIGHT = (255, 255, 255)
PB_BAR = (128, 128, 128)            # ProgressBar.java:23 — Color.gray


def draw_progress_bar(p: Painter, progress=None):
    """ProgressBar.java:39-57 and :134-148.

    The empty state is a flat #EDEDED fill, not an empty trough — so when
    nothing is running the status text has the whole row to itself and there is
    no visible widget at all. Drawing an idle trough is a common way to get this
    subtly wrong.
    """
    if progress is None:
        p.set_color(BACKGROUND)
        p.fill_rect(0, 0, PROGRESS_W, PROGRESS_H)
        return
    p.set_color(PB_FILL)
    p.fill_rect(3, 5, 113 - 2, 14 - 2)
    p.set_color(PB_BEVEL_DARK)
    p.draw_line(2, 4, 2, 4 + 13)
    p.draw_line(3, 4, 2 + 111, 4)
    p.set_color(PB_BEVEL_LIGHT)
    p.draw_line(3, 17, 114, 17)
    p.draw_line(114, 4, 114, 16)
    p.set_color(PB_BAR)
    p.fill_rect(3, 5, int(112 * progress), 13)
