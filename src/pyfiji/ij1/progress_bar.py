"""TRANSCRIPTION — ij/gui/ProgressBar.java, bottom-right of the main window.

Two halves, and until #32 only the first was here: what the widget *looks* like,
and **when it redraws at all**. The second half is a state machine with a clock in
it (`show`, `:77-110`), and it decides whether a command that reports progress
2,000 times paints 2,000 times or twenty — so it is not decoration, and it belongs
in the module named after the class that owns it rather than in the Qt widget.
"""
import time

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


THROTTLE_MS = 90        # ProgressBar.java:104 — "more than 90 ms have passed"


class ProgressBar:
    """ProgressBar's *state*, ProgressBar.java:15-24 and :77-131.

    Not a widget. `show` returns True when ij1 would have called `repaint()`, and
    the caller draws — which keeps the throttle testable without a clock and
    without Qt, and keeps `draw_progress_bar` a pure function of `progress`.

    `batch_mode` and `Interpreter.isBatchMode()` (`:93-94`) are both absent: PyFiji
    has no batch mode and no interpreter, so the early return they guard cannot be
    reached. Stated rather than stubbed.
    """

    def __init__(self):
        self.slow_x = 0.0           # :16
        self.fast_x = 0.0           # :17
        self.show_bar = False       # :18
        self.dual_display = False   # :20
        self.last_time = 0          # :19

    @property
    def progress(self):
        """What `draw_progress_bar` should be given — None when nothing is running.

        `showBar` is the flag ij1's `paint` consults (`:134-148`), and the idle
        state really is *no widget*, not a zero-length bar.
        """
        return self.slow_x if self.show_bar else None

    def show(self, progress, show_in_batch_mode=False, now_ms=None):
        """ProgressBar.show(double, boolean), :77-110. True if it would repaint.

        Four things happen in an order that matters:

        1. **`finished` is decided first**, and `progress >= 1` only finishes when
           the bar is *not* in dual display (`:81-84`). So a sub-process reporting
           1.0 does not erase the outer bar.
        2. The bar positions update *before* the batch-mode return, so state stays
           correct even when nothing draws.
        3. **Finishing bypasses the throttle entirely** (`:96-103`) — the erase is
           never dropped, which is why `IJ.showProgress(1.0)` can be relied on to
           clear the bar however fast the previous call was.
        4. Only then the throttle: `time - lastTime < 90 && progress != 1.0`
           (`:104-105`). The second clause looks redundant and is not — it is
           reachable exactly when `dual_display` is on and `progress` is 1.0, which
           is the one case step 1 did not treat as finished.

        `now_ms` is injected for the same reason `IJ.show_time` takes seconds: a
        wall-clock read inside a transcription makes the behaviour untestable.
        """
        if now_ms is None:
            now_ms = time.monotonic_ns() // 1_000_000
        finished = progress <= -1                            # :79-80
        if not self.dual_display and progress >= 1:           # :81-82
            finished = True
        if not finished:                                      # :83-90
            if progress < 0:
                self.slow_x = -progress
                self.fast_x = 0.0
                self.dual_display = True
            elif self.dual_display:
                self.fast_x = progress
            if not self.dual_display:
                self.slow_x = progress
        if finished:                                          # :96-103
            self.slow_x = 0.0
            self.fast_x = 0.0
            self.show_bar = False
            self.dual_display = False
            return True
        if now_ms - self.last_time < THROTTLE_MS and progress != 1.0:
            return False                                      # :104-105
        self.last_time = now_ms
        self.show_bar = True
        return True
