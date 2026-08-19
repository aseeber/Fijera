"""TRANSCRIPTION — ij/plugin/Animator.java, the plain-stack branch.

What the play-pause icon on a stack window's selector does when clicked, and the
reason #38 built it rather than drawing an inert control: in Fiji that icon *does*
something, so an icon that did nothing would be a divergence dressed as a
transcription. `CONTEXT.md`'s fifteenth caution covers a widget **measured** inert
(the task monitor, [#15](https://github.com/aseeber/PyFiji/issues/15)); this one was
measured live.

**One of six arguments is built.** `Animator` backs six menu rows — `next`,
`previous`, `set` from `IJ_Props.txt` (`stacks03`-`stacks05`), and `start`, `stop`,
`options` from the `Animation ` submenu ij1 adds in code (`Menus.java:177`). Only
`start` and `stop` are here. The other four raise `NotTranscribed`, which is what
ADR 0008's shape asks for: a class named after a file is only as transcribed as the
branch you reach.

**Three branches of `startAnimation`, and this is the third.** ij1 has one loop for a
hyperstack's frames (`:109-139`), one for its slices (`:141-171`), and one for a plain
stack (`:173-211`). Hyperstacks are this map's fog, so the first two raise as well —
and the raise is reachable, not decorative: `ImagePlus.is_hyperstack` is true for the
fixture folder imported whole.

**The rate is a preference, and the team's is not ij1's.** `animationRate` is seeded
by `Prefs.getDouble(Prefs.FPS, 7.0)` in a static initialiser (`:12`); the team's file
says **60.0**. So `fps` is the **first** behaviour key PyFiji reads — ADR 0011 expected
`.zproject.method` to be, because it is milestone 2's dialog default, but this landed
first — and a PyFiji reading nothing would animate 8.6x slower than their Fiji. At 60
fps over 24 MB slices neither reaches the target; ij1 falls behind by design
(`Thread.yield()` when late, `:190-191`) and so does this.

Two things deliberately not reproduced:

  * **`Thread.currentThread().setPriority(Thread.MIN_PRIORITY)`** (`:97`). CPython
    has no thread priority to set. The intent — do not starve the UI — is carried by
    the GIL releasing on every `IJ.wait`.
  * **The status line's other content.** ij1 shows `N fps` only while the cursor is
    *off* the image and calls `imp.updateStatusbarValue()` when it is on
    (`:185-187,209-210`), because `ImageCanvas.cursorOverImage` is `!mouseExited`
    (`ImageCanvas.java:600-602`) — a canvas field `ij1/` cannot see, whose
    alternative needs a cursor position that only exists in `ui/`. So PyFiji always
    shows the rate. A real divergence, and a one-line one to close once the canvas
    reports its own mouse state.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import image_window, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `Animator.animationRate`, `Animator.java:12` — `private static double`, seeded from
#: the preference in a static initialiser. Read lazily rather than at import, because
#: `prefs.load` must run before any `get` (its ordering guard says so) and a
#: module-level read would fire whenever this module is first imported. Read **once**
#: either way, which is the semantics of the static.
_animation_rate: float | None = None

#: `firstFrame`, `lastFrame`, `Animator.java:13` — 0 until `Animation Options...`
#: sets them, and `startAnimation` treats out-of-range as "the whole stack" (`:91-92`).
#: They stay 0 here because `run`'s `options` branch raises (`:113-114`), which is the
#: whole of what that row waits on. (~~*"that dialog needs `GenericDialog`"*~~ until #153:
#: `GenericDialog` landed at [#37](https://github.com/aseeber/PyFiji/issues/37) and the
#: dialog stopped being the gap that day. Three more copies of this sentence were in
#: `calibration.py`, `ui/stack_window.py` and `tests/test_stack_window.py` — one of them
#: eleven lines above an assertion that already named `Animator.run`.)
_first_frame = _last_frame = 0


def frame_rate():
    """Animator.getFrameRate, Animator.java:394-396 — and the initialiser behind it."""
    global _animation_rate
    if _animation_rate is None:
        _animation_rate = prefs.get(prefs.FPS)             # :12
    return _animation_rate


def reset():
    """Not ij1's — a static read once has no reset, and tests need one."""
    global _animation_rate
    _animation_rate = None


class Animator:
    """Animator, Animator.java:10-398. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Animator.run, Animator.java:23-82 — the guards, then the dispatch.

        The order matters. **Stack first, lock second**: a single image gets
        *"Stack required."* in a dialog and a locked stack gets a beep, so clicking
        the icon of an image a command is converting complains in the way ADR 0009's
        greyed sliders already imply rather than starting an animation that would
        fight the conversion for the same slices.
        """
        imp = WindowManager.current_image
        if imp is None:
            IJ.no_image()                                  # `IJ.getImage()`, :24
            return
        if imp.stack_size() < 2:                           # :25-27
            IJ.error("Stack required.")
            return
        if imp.locked:                                     # :28-29
            IJ.beep()
            IJ.show_status(f'Image is locked: "{imp.title}"')
            return
        # :30-38 — ij1 checks `win instanceof StackWindow` and, if the image is not in
        # one, just steps a slice. Not reachable here: #38 chose the window class from
        # the stack size (`ui/main_window.open_image`), so a shown stack is in a
        # StackWindow and an unshown one has no window at all — and the four arguments
        # that branch touches (`next`, `previous`) are not built.
        if arg == "start":                                 # :49-52
            self.start_animation(imp)
        elif arg == "stop":                                # :57-60
            self.stop_animation(imp)
        else:
            raise NotTranscribed(
                f"Animator.run's {arg!r} branch (Animator.java:44-81)")

    def stop_animation(self, imp):
        """Animator.stopAnimation, Animator.java:84-87.

        The wait is ij1's and it is not incidental: `setAnimate(false)` only ends the
        *other* thread's loop on its next pass, so stopping returns before the last
        frame has necessarily been drawn. ij1 waits half a second plus one frame
        period to let it finish, which is what makes a stop-then-start pair land in
        the right order rather than racing.
        """
        imp.set_animate(False)                             # :85
        IJ.wait(500 + int(1000.0 / frame_rate()))          # :86

    def start_animation(self, imp):
        """Animator.startAnimation, Animator.java:89-212 — the plain-stack loop.

        Clicking a *running* animation stops it (`:93-94`), which is why one command
        and one icon suffice for both directions and why `Stop Animation` is a
        separate row rather than the only way back.
        """
        n_slices = imp.stack_size()
        first, last = _first_frame, _last_frame            # :90
        if not (1 <= first <= n_slices and 1 <= last <= n_slices):
            first, last = 1, n_slices                      # :91-92
        if imp.get_animate():                              # :93-94
            self.stop_animation(imp)
            return
        imp.set_animate(True)                              # :95
        cal = imp.calibration
        rate = self._rate_for(cal)
        if imp.is_hyperstack():                            # :109,141
            raise NotTranscribed(
                "Animator.startAnimation's hyperstack branches "
                "(Animator.java:109-171)")
        self._loop(imp, cal, rate, first, last)

    def _rate_for(self, cal):
        """Animator.java:99-105 — the calibration overrides the preference.

            if (cal.fps!=0.0) animationRate = cal.fps;
            if (animationRate<0.1) { animationRate = 1.0; cal.fps = animationRate; }

        Note that both assignments are to the **static**, so an image with its own
        fps changes the rate for every later animation of every other image. Kept:
        it is observable, and a per-call rate would quietly diverge. A fresh import
        has `cal.fps == 0.0`, so the preference is what runs.
        """
        global _animation_rate
        rate = frame_rate()
        if cal.fps != 0.0:                                 # :100-101
            rate = cal.fps
        if rate < 0.1:                                     # :102-105
            rate = 1.0
            cal.fps = rate
        _animation_rate = rate
        return rate

    def _loop(self, imp, cal, rate, first, last):
        """Animator.java:173-211 — the plain stack's loop, and the fps counter.

        `next_time` accumulates `round(1000/rate)` **milliseconds** rather than
        being recomputed from the start, so the period does not drift; when a frame
        overruns, the next wait is short or absent and ij1 yields instead
        (`:188-191`). `time.monotonic` is what stands in for
        `System.currentTimeMillis` — a wall clock that can step backwards would make
        the loop hang on a `wait`, and ij1's exposure to that is a bug PyFiji has no
        reason to reproduce.

        The bounds arithmetic is ij1's, including the part that looks wrong:
        overshooting sets the slice to `first+1` or `last-1` rather than to the bound
        itself (`:194-206`), so a 2-slice stack with `loop` set oscillates between
        the two ends without ever resting on one.
        """
        slice_no = imp.current_slice                       # :41, `slice`
        increment = 1                                      # :98
        next_time = time.monotonic() * 1000.0              # :96
        start_time = next_time                             # :173
        count, fps = 0, 0.0                                # :174-175
        while imp.get_animate():                            # :176
            now = time.monotonic() * 1000.0                # :177
            count += 1                                     # :178
            if now > start_time + 1000.0:                  # :179-183
                start_time = now
                fps, count = count, 0
            IJ.show_status(f"{int(fps + 0.5)} fps")         # :186-187
            if now < next_time:                            # :188-189
                IJ.wait(int(next_time - now))
            next_time += round(1000.0 / rate)              # :192
            slice_no += increment                          # :193
            if slice_no < first:                           # :194-197
                slice_no = first + 1
                increment = 1
            if slice_no > last:                            # :198-206
                if cal.loop:
                    slice_no = last - 1
                    increment = -1
                else:
                    slice_no = first
                    increment = 1
            if imp.locked:                                 # :207
                # **Returns with the flag still set**, so the icon stays on the pause
                # bars and nothing will restart the loop until something clears it.
                # ij1's, transcribed rather than tidied: a locked image means a
                # command owns the slices, and `setAnimate(false)` here would repaint
                # the icon from a thread that is about to be told to stop anyway.
                return
            image_window.show_slice(imp, slice_no)         # :208

#: The two labels a click actually runs, of the six this class is registered under — the
#: declaration `executer.ROW_DECLARATIONS`' contract requires of every multi-label module, added
#: by [#141](https://github.com/aseeber/PyFiji/issues/141). Its absence is what let
#: `tools/command_survey.py` report all six as running for four tickets: `is_built` asked the
#: **class**, and `Animator.run` dispatches on the argument (`Animator.java:44-81`), so a class
#: name cannot say which arm a row takes. The other four are measured, not read — the survey's
#: `an unbuilt arm` bucket counts them and
#: `tests/test_command_registry.py::test_every_label_outside_built_labels_refuses_by_name`
#: clicks each one.
BUILT_LABELS = ("Start Animation [\\]", "Stop Animation")

#: `Animator`'s six rows, in the order `IJ_Props.txt` declares them. Two are built; the other four
#: are registered anyway, for the reason `converter.MENU_ROWS`' seven are — a click that says
#: *"Not built yet: Set Slice..."* in the status bar beats a menu row that does nothing and gives
#: no reason.
#:
#: **The labels were read off the props file rather than guessed.** `animation_01`'s `[\\]` is a
#: Java Properties escape, so the label on screen is `Start Animation [\]` with one backslash.
MENU_ROWS = {
    "Next Slice [>]": "next",                             # stacks03
    "Previous Slice [<]": "previous",                     # stacks04
    "Set Slice...": "set",                                # stacks05
    "Start Animation [\\]": "start",                      # animation_01
    "Stop Animation": "stop",                             # animation_02
    "Animation Options...": "options",                    # animation_03
}
MENU_COMMAND = Animator
