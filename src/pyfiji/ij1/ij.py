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

`Undo` (`ij/Undo.java`) has its own module now, `ij1/undo.py`, and `Edit ▸ Undo`
runs (`ij1/commands.py`, docs/adr/0010-undo.md). This docstring used to say it was
absent and that *"a converted image is undoable in Fiji and is not in PyFiji"* —
**half of that was wrong and the correction is worth keeping.**
`Undo.setup(Undo.TYPE_CONVERSION, imp)` sits inside `Converter`'s single-image
branch (`Converter.java:96`) and the stack branch has no `setup` at all, so a
*stack* conversion is not undoable in Fiji either — measured on the team's own
install, `tools/undo_reference.js`. The gap that really existed was one path on
single-plane images, which is reachable with the slice's own PGMs.

`IJ.outOfMemory` (`IJ.java:752-753`) is one of the two `Undo.reset()` sites this
module would own, and it is absent along with the rest of `IJ`'s error plumbing.
The other is `ImageJ.mousePressed` (`ImageJ.java:404`), which is `ui/`'s because it
is a widget event; `ij1/undo.py` lists all four reachable reset sites in one place.

`showStatus`'s **status-bar protection** is not here either, and it is the same
call — a message beginning `!` claims the bar and suppresses that *same thread's*
later plain messages until another thread writes (`IJ.java:452-462`, over
`protectStatusBar` and `statusBarThread` at `:87-88`). It is thread-keyed, so #32
is the first ticket where it could mean anything; no PyFiji command sends a `!`
message, so by this module's own rule it waits for one that does. The mechanism is
written down here because the *absence* is the thing a later reader needs — a
command whose important message keeps being overwritten is looking for this.
"""
from __future__ import annotations

import math
import threading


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

    The `*_listener` attributes are the seam: the UI sets them, tests read the
    recorded lists. With none set, everything is still recorded, so a command run
    headless is fully observable — which is how `tests/test_convert.py` checks that
    `Converter` shows `Converting to 8-bit...` at all.

    **Since #32 a command runs on its own thread, so every listener here is called
    from one.** ij1 needs no equivalent care — `ImageJ.showStatus` is a bare
    `statusLine.setText` (`ImageJ.java:312-314`) and AWT tolerates it — but Qt
    forbids touching a widget off the GUI thread. The hop is deliberately *not*
    here: this class calls its listeners synchronously, exactly as ij1 does, and
    the listeners `pyfiji.ui` installs are what marshal (ADR 0009). So `ij1/` stays
    thread-unaware and a test still sees a plain function call.

    **The escape flag is the exception that is genuinely shared state.**
    `escape_pressed` is written by the GUI thread — a key press — and read by the
    worker, which is the whole point of it.
    """

    def __init__(self):
        self.status_listener = None
        self.log_listener = None
        self.progress_listener = None
        self.beep_listener = None
        self.statuses: list[str] = []
        self.logs: list[str] = []
        self.progress: list[float] = []
        self.beeps = 0
        # IJ.java:75 — `private static boolean escapePressed`.
        self._escape_pressed = False

    # -- IJ.showStatus, IJ.java:519 ---------------------------------------
    def show_status(self, s):
        self.statuses.append(s)
        if self.status_listener is not None:
            self.status_listener(s)

    # -- IJ.showProgress, IJ.java:774-776 ---------------------------------
    def show_progress(self, progress):
        """`if (progressBar!=null) progressBar.show(progress, false)` — no more.

        Every rule about *whether* the bar redraws lives in `ProgressBar.show`
        (`ij1/progress_bar.py`), which is where ij1 has it: the 90 ms throttle, the
        `progress >= 1` erase, and the dual-display dot. So this records the call
        unconditionally and the throttle happens downstream — a test can therefore
        count what a command *reported*, which is a property of the command, and
        separately check what would be *drawn*, which is a property of the clock.
        """
        self.progress.append(float(progress))
        if self.progress_listener is not None:
            self.progress_listener(float(progress))

    # -- IJ.showProgress(int,int), IJ.java:785-791 -------------------------
    def show_progress_index(self, current_index, final_index):
        """The two-argument overload, which is a **different fraction**.

        `ProgressBar.show(int,int)` computes `(abs(current)+1)/abs(final)`
        (`ProgressBar.java:118-131`) — note the `+1`, so a zero-based loop index
        reports `1/n` on its first pass and reaches `1.0` on its last. Callers use
        it with a bare loop counter (`Opener.java:889` passes `i` and `info.length`),
        and computing `i/n` instead would leave the bar one slice short of full for
        the whole read.

        ij1's `setBatchMode(false)` when the two are equal (`:788-789`) has no
        counterpart: PyFiji has no batch mode.
        """
        self.show_progress((abs(current_index) + 1.0) / abs(final_index))

    # -- IJ.beep, IJ.java:920-922 -----------------------------------------
    def beep(self):
        """`Toolkit.getDefaultToolkit().beep()`.

        A fifth seam, and the lock is what needed it: `ImagePlus.lock` beeps when
        another thread holds the image (`ImagePlus.java:206`), and `Opener`'s escape
        poll beeps on cancel (`Opener.java:850`). Counted rather than sounded here
        for the same reason the others are recorded — a beep is observable
        behaviour, and a test that cannot see it cannot tell a refused lock from a
        silently skipped one.
        """
        self.beeps += 1
        if self.beep_listener is not None:
            self.beep_listener()

    # -- IJ.escapePressed / IJ.resetEscape, IJ.java:2388-2397 -------------
    def escape_pressed(self):
        """True if Escape was pressed since the last command started.

        **This is the whole of ij1's cancel protocol as a callee sees it**, and it
        is a poll rather than an interrupt: 28 sites in 22 files check it inside
        their loops, and a loop that does not check cannot be stopped. The
        obligation is per command, cheap to forget, and invisible when forgotten —
        which is stated here because there is nowhere else it would be read.

        Two of those sites disagree about what stopping *means*, so "reproduce the
        cancel" is a decision per loop and not once:

          * `Opener.openTiffStack:849-853` beeps, clears the progress bar and
            **returns null** — the open is abandoned and there is no image.
          * `FolderOpener:376-377` beeps and **breaks** — the stack keeps whatever
            slices were already read.
        """
        return self._escape_pressed

    def reset_escape(self):
        """`escapePressed = false`, IJ.java:2395-2397.

        Called by `Executer`'s *threaded* constructor (`Executer.java:46`) and not
        by its same-thread one — so a command run through `IJ.run` inherits whatever
        escape state was left behind, where a menu click always starts clear. That
        asymmetry is ij1's, and `executer.py` reproduces it rather than tidying it.
        """
        self._escape_pressed = False

    def set_escape_pressed(self):
        """`IJ.setKeyDown(KeyEvent.VK_ESCAPE)`'s one effect, IJ.java:1120-1122.

        Not a method ij1 has: its `setKeyDown` is a switch over every modifier, and
        Escape is one case. PyFiji has no modifier tracking to hang the rest on, so
        the case is named directly — the alternative is a `set_key_down` that
        handles one key and looks like it handles six.

        **The escape *flag* is only one of three things ij1 does with the key.**
        `ImageJ.abortPluginOrMacro` (`ImageJ.java:645-663`) runs as well, and its
        precedence is: a ROI mid-modification wins and returns — so Escape cancels
        a *drag* and no command hears about it — then `win.running`/`running2` go
        false, then `Macro.abort()` and `Interpreter.abort()`, and it beeps only if
        an interpreter is running. PyFiji has no ROI modification state machine and
        no interpreter, so two of the three branches have nothing to act on; the
        window flags are polled by `ParticleAnalyzer` and `ImageCanvas` alone
        (`:608,640` and `:1117-1121`), neither of which exists here.
        """
        self._escape_pressed = True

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
