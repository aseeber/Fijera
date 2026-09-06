"""TRANSCRIPTION — ij/plugin/Animator.java, the plain-stack branch.

What the play-pause icon on a stack window's selector does when clicked, and the
reason #38 built it rather than drawing an inert control: in Fiji that icon *does*
something, so an icon that did nothing would be a divergence dressed as a
transcription. `CONTEXT.md`'s fifteenth caution covers a widget **measured** inert
(the task monitor, [#15](https://github.com/aseeber/PyFiji/issues/15)); this one was
measured live.

**All six arguments are built**, as of [#303](https://github.com/aseeber/PyFiji/issues/303).
`Animator` backs six menu rows — `next`, `previous`, `set` from `IJ_Props.txt`
(`stacks03`-`stacks05`), and `start`, `stop`, `options` from the `Animation ` submenu ij1
adds in code (`Menus.java:177`). (~~*"Only `start` and `stop` are here. The other four raise
`NotTranscribed`"*~~ — that was #38's shape and it was ADR 0008's: a class named after a file
is only as transcribed as the branch you reach.)

**Hyperstacks are still the fog, and they are the fog in six more places.** ij1 asks
`isDisplayedHyperStack()` in `startAnimation` (`:109,141`), `doOptions` (`:217,235,248`),
`nextSlice` (`:267`), `previousSlice` (`:296`), `changeSlice` (`:325`) and `setSlice`
(`:362`), and every one of those branches raises here. `_hyperstack_fog` is the one raise
they share, and what it tests is **`ImagePlus.is_hyperstack`, which is not the same
question**: ij1's asks whether the image is *in a `StackWindow` showing more than one
scrollbar* (`ImagePlus.java:1311-1313`), and this one asks whether the data has more than
three axes (`:1296-1298`). The two differ in exactly one direction — an image whose shape is
a hyperstack but which was opened as a plain stack takes ij1's plain branch and is refused
here — so this is an **over**-refusal and never a silent wrong answer. It is #38's reading,
kept because the alternative is `StackWindow.hyperStack`, a flag `ij1/image_window.py`
computes inside `scrollbar_axes` and does not return.

**Three branches of `startAnimation`, and the third is the one that runs.** ij1 has one loop
for a hyperstack's frames (`:109-139`), one for its slices (`:141-171`), and one for a plain
stack (`:173-211`). The raise is reachable, not decorative: `ImagePlus.is_hyperstack` is true
for the fixture folder imported whole.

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

    **`imp.updateStatusbarValue()` is the same absence and #303 added four more call
    sites of it** — `run`'s `:36` and the tail of `nextSlice` (`:292`),
    `previousSlice` (`:321`) and `changeSlice` (`:358`). It is
    `ic.getCursorLoc()` into `mouseMoved` (`ImagePlus.java:2798-2803`), so with no
    cursor there is nothing to show and ij1 itself does nothing: `loc==null` skips
    the call. Every one of the four is a comment rather than a raise for that reason
    — a row that refused here would refuse over a `null` ij1 walks past.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import calibration, generic_dialog, image_window, prefs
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
#: (~~*"They stay 0 here because `run`'s `options` branch raises"*~~ until #303, which built
#: that branch; ~~*"that dialog needs `GenericDialog`"*~~ until #153, because `GenericDialog`
#: landed at [#37](https://github.com/aseeber/PyFiji/issues/37) and the dialog stopped being
#: the gap that day. Three more copies of the older sentence were in `calibration.py`,
#: `ui/stack_window.py` and `tests/test_stack_window.py` — one of them eleven lines above an
#: assertion that already named `Animator.run`.)
#:
#: **`doOptions` writes 0 back over 1-and-the-whole-stack** (`:252-253`), so the pair still
#: reads 0 after a dialog whose fields were left alone — which is what the reference recorded
#: (`docs/wayfinder/recorded-defaults.tsv`: `speed=60 first=1 last=17`, and the cell's only
#: `after` term is the calibration). A ticket reading these two as "never set" would be right
#: about the value and wrong about why.
_first_frame = _last_frame = 0


def frame_rate():
    """Animator.getFrameRate, Animator.java:394-396 — and the initialiser behind it."""
    global _animation_rate
    if _animation_rate is None:
        _animation_rate = prefs.get(prefs.FPS)             # :12
    return _animation_rate


def reset():
    """Not ij1's — a static read once has no reset, and tests need one.

    **Three statics and not one, since #303.** `Animation Options...` is the writer of
    `_first_frame` and `_last_frame` (`:249-253`), so they now outlive the row that set
    them exactly the way ij1's do — the shape
    [#222](https://github.com/aseeber/PyFiji/issues/222) is about — and a test that drove
    `options` before one that drives `start` would otherwise hand it a range.

    A **fourth** static that row writes is not reset here: `Calibration.loopBackAndForth`
    lives in `calibration.py` and is reset there, because it is that module's field and a
    reset reaching across modules would be a second place to look.
    """
    global _animation_rate, _first_frame, _last_frame
    _animation_rate = None
    _first_frame = _last_frame = 0


class Animator:
    """Animator, Animator.java:10-398. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Animator.run, Animator.java:23-82 — the guards, then the dispatch.

        The order matters. **Stack first, lock second**: a single image gets
        *"Stack required."* in a dialog and a locked stack gets a beep, so clicking
        the icon of an image a command is converting complains in the way ADR 0009's
        greyed sliders already imply rather than starting an animation that would
        fight the conversion for the same slices.

        **`:30-38` is the live path for every image PyFiji has not shown**, and this
        method said it was unreachable from #38 until #303. (~~*"Not reachable here: #38
        chose the window class from the stack size, so a shown stack is in a StackWindow and
        an unshown one has no window at all — and the four arguments that branch touches
        (`next`, `previous`) are not built"*~~.) The first half of that reading is still
        right and is why `win is None` is the whole test below: PyFiji's only shown stack is
        a `StackWindow`, so ij1's second disjunct — `!(win instanceof StackWindow)` — cannot
        fire and the disjunction collapses. The second half is what #303 falsified by
        building the arms, and `WindowManager.set_current_image` on an image nothing opened
        is exactly the state that reaches it.

        It is not a shortcut around the `StackWindow` arms; it is a **different answer**, and
        three of these rows take it:

          * `next` and `previous` reach `ImagePlus.setSlice` directly (`:33,35`) — so no
            `alt` decade step, no clamp at either end, and none of
            `StackWindow.setSlice`'s locked-image beep. The clamp is the guard at
            `ImagePlus.java:1971` instead, which does nothing rather than pinning to the
            end: `previous` at slice 1 leaves slice 1 in both arms, by two different
            mechanisms.
          * `set` does **nothing at all**. `Set Slice...` on an unshown stack opens no
            dialog, because the branch matches every argument but `options` and only
            `next` and `previous` have an `if` inside it.
          * `start` and `stop` also fall in and return, and that is a divergence PyFiji
            already had: this method used to reach `start_animation` with `win` null, and
            ij1 never does. Fixed by transcribing the branch rather than by a guard of its
            own — `tests/test_stack_window.py` opens a window for every animation test,
            which is why nothing had noticed.

        `:36`'s `if (win!=null) imp.updateStatusbarValue()` is therefore dead here, because
        the only way into the branch is `win == null`. Kept as a citation, not as code.
        """
        imp = WindowManager.current_image
        if imp is None:
            IJ.no_image()                                  # `IJ.getImage()`, :24
            return
        n_slices = imp.stack_size()                        # :25
        if n_slices < 2:                                   # :26-27
            IJ.error("Stack required.")
            return
        if imp.locked:                                     # :28-29
            IJ.beep()
            IJ.show_status(f'Image is locked: "{imp.title}"')
            return
        if imp.win is None and arg != "options":           # :30-31
            if arg == "next":                              # :32-33
                imp.set_slice(imp.current_slice + 1)
            elif arg == "previous":                        # :34-35
                imp.set_slice(imp.current_slice - 1)
            # :36 — `if (win!=null) imp.updateStatusbarValue()`. Unreachable: see above.
            return                                         # :37
        imp.materialise_stack()                            # :40, `imp.getStack()`
        slice_no = imp.current_slice                       # :41
        # :42 — `IJ.register(Animator.class)`, ij1 keeping the class from being unloaded so
        # the three statics above survive between clicks. Python's module object is that
        # guarantee, so there is nothing to transcribe; the idiom is `image_math.py`'s.
        if arg == "options":                               # :44-47
            self.do_options(imp, n_slices)
        elif arg == "start":                               # :49-52
            self.start_animation(imp)
        elif arg == "stop":                                # :57-60
            self.stop_animation(imp)
        elif arg == "next":                                # :62-68
            if prefs.bit(prefs.REVERSE_NEXT_PREVIOUS_ORDER_BIT):   # :63
                self.change_slice(imp, n_slices, slice_no, 1)      # :64
            else:
                self.next_slice(imp, n_slices, slice_no)           # :66
        elif arg == "previous":                            # :70-76
            if prefs.bit(prefs.REVERSE_NEXT_PREVIOUS_ORDER_BIT):   # :71
                self.change_slice(imp, n_slices, slice_no, -1)     # :72
            else:
                self.previous_slice(imp, n_slices, slice_no)       # :74
        elif arg == "set":                                 # :78-81
            self.set_slice(imp, n_slices, slice_no)
        # :82 — ij1's `run` has no `else`: an argument matching none of the six falls out
        # of the last `if` and returns. `executer` cannot hand one over, because
        # `MENU_ROWS` below is where the arguments come from.

    def _hyperstack_fog(self, method, sites):
        """The one raise the six `isDisplayedHyperStack()` branches share.

        Tested on `ImagePlus.is_hyperstack`, which asks a different question and answers
        `True` strictly more often — the module header says which way that leans and why the
        window's own flag is not available to ask instead.
        """
        raise NotTranscribed(
            f"Animator.{method}'s displayed-hyperstack branch (Animator.java:{sites})")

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
            self._hyperstack_fog("startAnimation", "109-171")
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

    def do_options(self, imp, n_slices):
        """Animator.doOptions, Animator.java:214-264 — `Animation Options...`.

        **Both arms of this row are measured, and they are 300 seconds apart.** The
        reference's `command-effects.tsv` cell is the macro arm and its whole effect is
        `img.cal=…,0,…` becoming `…,60,…` — one calibration write, 3 ms — because
        `GenericDialog.getNextBoolean` answers `isMatch(options, key+" ")` and no key of
        the sweep's one options string can match, so *Start Animation* reads **false**
        however the box is drawn. `docs/wayfinder/recorded-defaults.tsv:35` then re-drove
        the row with the click's own recorded arguments — `speed=60 first=1 last=17 start`
        — and it **TIMED OUT at 300033 ms** with `stopped=animation` and `img.slice=1>4`.
        Same row, same specimen, two arms: one writes a number, the other never returns.
        That is what `:262-263` is, and it is why this method ends in `start_animation`
        rather than in a flag.

        Three things about the defaults are ij1's and none is obvious:

          * **`:215-216` repairs the range before drawing it and `:252-253` writes it back
            to zero.** So the fields say `1` and `17` on a 17-slice stack and the statics
            hold `0` again the moment OK is pressed — the reference recorded exactly
            `first=1 last=17` on the 17-slice specimen and `last=16` on the 16-slice one,
            which `tools/recorded_defaults.py` uses as its worked example of a *specimen*
            reading rather than a defect.
          * **`decimalPlaces` is a cast and not a rounding** (`:232`): `(int)animationRate
            == animationRate` is 0 places for a whole rate and 3 otherwise, so this box's
            60.0 draws `60` and a calibration's 7.5 would draw `7.500`.
          * **`speed` is clamped above and not below.** `:257` pins it at 1000 and `:258`
            is ij1's own commented-out `if (speed<0.1)`, so a 0 typed here reaches `:260`,
            fails `!= 0.0`, and leaves `cal.fps` alone while the static goes to zero —
            after which `frame_rate()` answers 0 and `_rate_for`'s `< 0.1` arm repairs it
            to 1.0 on the next animation. Transcribed with the dead line cited, because the
            repair one method over is what makes the missing clamp survivable.
        """
        global _animation_rate, _first_frame, _last_frame

        if not (1 <= _first_frame <= n_slices                 # :215-216
                and 1 <= _last_frame <= n_slices):
            _first_frame, _last_frame = 1, n_slices
        if imp.is_hyperstack():                              # :217-225
            self._hyperstack_fog("doOptions", "217-225,235-238,248-251")
        start = imp.win is not None and not imp.get_animate()  # :226
        cal = imp.calibration                                 # :227
        rate = frame_rate()                                   # the static, read lazily
        if cal.fps != 0.0:                                    # :228-229
            _animation_rate = rate = cal.fps
        elif cal.frame_interval != 0.0 and cal.time_unit == "sec":   # :230-231
            _animation_rate = rate = 1.0 / cal.frame_interval
        decimal_places = 0 if int(rate) == rate else 3        # :232
        gd = generic_dialog.GenericDialog("Animation Options")   # :233
        gd.add_numeric_field("Speed (0.1-1000 fps):", rate, decimal_places)   # :234
        gd.add_numeric_field("First Frame:", _first_frame, 0)     # :235-236
        gd.add_numeric_field("Last Frame:", _last_frame, 0)       # :237
        gd.add_checkbox("Loop Back and Forth", cal.loop)      # :239
        gd.add_checkbox("Start Animation", start)             # :240
        gd.show_dialog()                                      # :241
        if gd.was_canceled:                                   # :242
            if _first_frame == 1 and _last_frame == n_slices:  # :243-244
                _first_frame = _last_frame = 0
            return                                            # :245
        speed = gd.get_next_number()                          # :247
        _first_frame = int(gd.get_next_number())              # :248-249
        _last_frame = int(gd.get_next_number())               # :250
        if _first_frame == 1 and _last_frame == n_slices:     # :252-253
            _first_frame = _last_frame = 0
        cal.loop = gd.get_next_boolean()                      # :254
        calibration.set_loop_back_and_forth(cal.loop)         # :255
        start = gd.get_next_boolean()                         # :256
        if speed > 1000.0:                                    # :257
            speed = 1000.0
        # :258 — ij1's own `//if (speed<0.1) speed = 0.1;`, commented out in 1.54p.
        _animation_rate = speed                               # :259
        if _animation_rate != 0.0:                            # :260-261
            cal.fps = _animation_rate
        if start and imp.win is not None and not imp.get_animate():   # :262
            self.start_animation(imp)                         # :263

    def next_slice(self, imp, n_slices, slice_no):
        """Animator.nextSlice, Animator.java:266-293 — the plain-stack arm at `:283-291`.

        **The clamp pins rather than wrapping** (`:288-289`), which is the difference
        between this row and the animation loop it shares a class with: `start` at the last
        slice goes back to `first` (`:198-205`) and `Next Slice [>]` stays where it is.

        The `alt` decade step (`:284-285`) is transcribed rather than inlined, for
        `IJ.alt_key_down`'s stated reason — nothing in PyFiji presses a modifier, so the
        arm is unreachable from a gesture and is one place to fill in the day `ui/` reports
        them. It is also the only reason this method is not two lines.
        """
        if imp.is_hyperstack():                               # :267-282
            self._hyperstack_fog("nextSlice", "267-282")
        slice_no += 10 if IJ.alt_key_down() else 1            # :284-287
        if slice_no > n_slices:                               # :288-289
            slice_no = n_slices
        image_window.show_slice(imp, slice_no)                # :290
        # :292 — `imp.updateStatusbarValue()`, the cursor absence the header names.

    def previous_slice(self, imp, n_slices, slice_no):
        """Animator.previousSlice, Animator.java:295-322 — the plain-stack arm at `:312-320`.

        `docs/wayfinder/empty-cells.tsv`'s account of this row's empty cell is this method
        read backwards: the fixture's `prefs.options2=2` leaves `Prefs.reverseNextPreviousOrder`
        false, so `previous` takes this and not `changeSlice`, and at slice 1 the decrement
        to 0 is clamped back to 1 at `:317-318` before `swin.showSlice(1)` — a write of the
        value already there, which is why `img.slice` and `img.pos` were watching and moved
        nothing.
        """
        if imp.is_hyperstack():                               # :296-311
            self._hyperstack_fog("previousSlice", "296-311")
        slice_no -= 10 if IJ.alt_key_down() else 1            # :313-316
        if slice_no < 1:                                      # :317-318
            slice_no = 1
        image_window.show_slice(imp, slice_no)                # :319
        # :321 — `imp.updateStatusbarValue()`, as above.

    def change_slice(self, imp, n_slices, slice_no, pn):
        """Animator.changeSlice, Animator.java:324-359 — the arm behind the preference.

        Reached only when `Prefs.reverseNextPreviousOrder` is set, which the team's install
        does not have: `prefs.options2=2` is `USE_FILE_CHOOSER` alone, so the reference
        measured `nextSlice`/`previousSlice` and this method has no cell of its own. It is
        built rather than refused because the preference is one checkbox away
        (`Options.java:44`) and because the difference on a plain stack is real and is not
        the step:

            if (swin.getAnimate() && (channels*slices*frames==Math.max(...)))
                {stopAnimation(); return;}   // :329-330

        **A running animation is stopped instead of stepped**, and the product test is what
        makes that the plain stack's case: `1*17*1` equals `max(1,17,1)` exactly when only
        one axis is longer than 1. So with the preference set, `>` under a running animation
        is a pause; with it clear, `nextSlice` steps the slice out from under the loop and
        the loop keeps going from there.

        The clamp is at **both** ends here (`:352-355`) where the two sibling methods clamp
        at one each, because one method serves both directions.
        """
        if imp.get_animate() and (imp.n_channels * imp.n_slices * imp.n_frames    # :329
                                  == max(imp.n_channels, imp.n_slices, imp.n_frames)):
            self.stop_animation(imp)                          # :330
            return
        if imp.is_hyperstack():                               # :331-346
            self._hyperstack_fog("changeSlice", "331-346")
        slice_no += pn * 10 if IJ.alt_key_down() else pn      # :348-351
        if slice_no > n_slices:                               # :352-353
            slice_no = n_slices
        if slice_no < 1:                                      # :354-355
            slice_no = 1
        image_window.show_slice(imp, slice_no)                # :356
        # :358 — `imp.updateStatusbarValue()`, as above.

    def set_slice(self, imp, n_slices, slice_no):
        """Animator.setSlice, Animator.java:361-391 — `Set Slice...`, the plain-stack arm.

        One numeric field, and **the range is in the label rather than in a check**
        (`:384`): *"Slice (1-17):"* is a caption, so a 99 typed here reaches
        `ImagePlus.setSlice(99)` and is dropped by that method's own guard at
        `ImagePlus.java:1971` — the row neither clamps nor complains.

        The default is `slice`, which `run` set from `getCurrentSlice()` at `:41`, and that
        is the whole of why the measured cell is empty: the sweep's options string carries
        no `slice=` term, `Macro.getValue` at `GenericDialog.java:1197` falls back to the
        field's own text, and `setSlice(1)` writes the value already there.
        `docs/wayfinder/empty-cells.tsv` says exactly that and this is the code it describes.

        `:377-381`'s `IJ.recording()` block belongs to the hyperstack arm alone, so PyFiji's
        absent `Recorder` is not this row's gap.
        """
        if imp.is_hyperstack():                               # :362-381
            self._hyperstack_fog("setSlice", "362-381")
        gd = generic_dialog.GenericDialog("Set Slice")        # :383
        gd.add_numeric_field(f"Slice (1-{n_slices}):", slice_no, 0)   # :384
        gd.show_dialog()                                      # :385
        if not gd.was_canceled:                               # :386
            imp.set_slice(int(gd.get_next_number()))          # :387-388

#: All six labels a click runs, which is every label this class is registered under — the
#: declaration `executer.ROW_DECLARATIONS`' contract requires of every multi-label module, added
#: by [#141](https://github.com/aseeber/PyFiji/issues/141). Its absence is what let
#: `tools/command_survey.py` report all six as running for four tickets: `is_built` asked the
#: **class**, and `Animator.run` dispatches on the argument (`Animator.java:44-81`), so a class
#: name cannot say which arm a row takes.
#:
#: **It is the full set for the first time, and that is a weaker statement than it looks.**
#: #141's point was that a class name cannot say which arm a row takes, and a `BUILT_LABELS`
#: that happens to equal `MENU_ROWS` says nothing different from the class name — it is
#: `test_every_label_outside_built_labels_refuses_by_name`'s complement going empty for this
#: module, so nothing here is clicked by that test any more and every one of the six is
#: asserted by `tests/test_stack_window.py` against a measured cell instead. Four of the six
#: also keep a **reachable** `NotTranscribed` inside them (`_hyperstack_fog`), which is
#: exactly the shape #141 was written about: a built label is not a built method.
BUILT_LABELS = ("Next Slice [>]", "Previous Slice [<]", "Set Slice...",
                "Start Animation [\\]", "Stop Animation", "Animation Options...")

#: `Animator`'s six rows, in the order `IJ_Props.txt` declares them. All six run as of #303;
#: they were registered while unbuilt for the reason `converter.MENU_ROWS`' seven are — a click
#: that says *"Not built yet: Set Slice..."* in the status bar beats a menu row that does
#: nothing and gives no reason.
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
