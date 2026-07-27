"""TRANSCRIPTION — ij/IJ.java, the static facade every command talks through.

ij1's `IJ` is a class of static methods over static state, and so is
`WindowManager`. Reproducing that literally would make every call site read like
ij1's — which is the point — at the cost of leaving no seam: a command's status
messages and log lines would have nowhere to go in a test, and nothing to go
*to* before a main window exists.

**So the state is held in an instance and the module holds the instance**
(#29's decision). `IJ.show_status(...)` reads exactly as `IJ.showStatus(...)`
does, one citation still resolves to one line, and `ij.IJ = MyFake()` swaps the
world for a test without a Qt event loop. The indirection is the only structural
departure from ij1 in this module; everything else is cited.

WHAT IS DELIBERATELY NOT HERE
=============================

`IJ` is ~2,900 lines and most of it is macro plumbing, dialogs and the
`run(String)` command dispatcher. Only what `Converter` actually calls is
transcribed: `showStatus`, `showProgress`, `log`, `error`, `showTime`, `d2s`, and
`noImage`. Adding the rest as stubs would make `ij1/` look more finished than it
is; each is added when a command needs it.

`Undo` (`ij/Undo.java`) is **not** here and not stubbed. `Converter.convert`
calls `Undo.setup(Undo.TYPE_CONVERSION, imp)` on the single-image path
(`Converter.java:96`), so a converted image is undoable in Fiji and is not in
PyFiji. That is a real gap, recorded as such rather than papered over with a
no-op that would make the call site look complete: `Edit ▸ Undo` is not wired to
anything either, so nothing currently *could* observe it.
"""
from __future__ import annotations

import math


def d2s(n, decimal_places=2):
    """IJ.d2s — ij1's number formatting, via `DecimalFormat`.

    **ij1 rounds two different ways and this is the other one.** `df[0]` is
    `new DecimalFormat("0", dfs)` with no `setRoundingMode` call (`IJ.java:113-117`),
    so it takes Java's default of **HALF_EVEN**: `d2s(0.5, 0)` is `"0"` and
    `d2s(1.5, 0)` is `"2"`. That is the opposite of `Math.round`, which is half-up
    and is what `ShortProcessor.setMinAndMax` applies to a display range
    (`image_plus.java_round`). Using one where ij1 uses the other is the shape of
    `CONTEXT.md`'s ninth caution, and the two live four lines apart here so that
    reaching for the wrong one is hard.

    Python's fixed formatting is also half-even, so it is the transcription.

    Two limits, both stated rather than papered over. Only the ordinary branch is
    here — ij1 also returns `"NaN"`, `"3.4e38"` and `"-3.4e38"` for the float
    sentinels and switches to scientific notation for `decimal_places < 0`. And for
    a value the double cannot hold exactly (2.345 is not 2.345), Java's and
    Python's formatters can differ in the last digit; that is **unmeasured**, and
    it reaches status text only, never a pixel.
    """
    if math.isnan(n):
        return "NaN"
    if decimal_places < 0:
        return f"{n:.{-decimal_places}E}"
    return f"{n:.{decimal_places}f}"


class Ij:
    """The bits of `ij.IJ` a command reaches for.

    `status_listener` and `log_listener` are the seam: the UI sets them, tests
    read the recorded lists. With neither set, everything is still recorded, so a
    command run headless is fully observable — which is how `tests/test_convert.py`
    checks that `Converter` shows `Converting to 8-bit...` at all.
    """

    def __init__(self):
        self.status_listener = None
        self.log_listener = None
        self.statuses: list[str] = []
        self.logs: list[str] = []
        self.progress: list[float] = []

    # -- IJ.showStatus, IJ.java:519 ---------------------------------------
    def show_status(self, s):
        self.statuses.append(s)
        if self.status_listener is not None:
            self.status_listener(s)

    # -- IJ.showProgress, IJ.java:456 -------------------------------------
    def show_progress(self, progress):
        self.progress.append(float(progress))

    # -- IJ.log, IJ.java:405 ----------------------------------------------
    def log(self, s):
        self.logs.append(s)
        if self.log_listener is not None:
            self.log_listener(s)

    # -- IJ.error, IJ.java:610 --------------------------------------------
    def error(self, title, msg=None):
        """ij1 shows a modal dialog. PyFiji records it and logs it: a dialog
        PyFiji cannot yet draw must not become a silently swallowed error."""
        text = f"{title}: {msg}" if msg is not None else title
        self.logs.append(f"<<error>> {text}")
        if self.log_listener is not None:
            self.log_listener(f"<<error>> {text}")

    # -- IJ.noImage, IJ.java:600 ------------------------------------------
    def no_image(self):
        self.error("There are no images open.")

    # -- IJ.showTime, IJ.java:963-984 -------------------------------------
    def show_time(self, imp, seconds, prefix="", n_slices=1):
        """The line a command leaves in the status bar when it finishes.

        Takes elapsed **seconds** where ij1 takes a start timestamp, because a
        wall-clock read inside a transcription makes the output untestable. ij1's
        two rate branches and its `str2 = ""` above a billion pixels/second are
        reproduced; its `if (seconds<=0.5 && macroRunning()) return;` early exit
        is not, since PyFiji has no macro interpreter to be running.
        """
        pixels = float(imp.width) * imp.height
        rate = (pixels * n_slices / seconds) if seconds else float("inf")
        if rate > 1_000_000_000.0:
            rate_str = ""
        elif rate < 1_000_000.0:
            rate_str = f", {d2s(rate, 0)} pixels/second"
        else:
            rate_str = f", {d2s(rate / 1_000_000.0, 1)} million pixels/second"
        self.show_status(f"{prefix}{d2s(seconds, 2)} seconds{rate_str}")


#: The module-level instance. Swap it to redirect a command's world; see the
#: module docstring on why this is an instance and not a set of module functions.
IJ = Ij()
