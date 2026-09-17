"""TRANSCRIPTION — ij/plugin/ScreenGrabber.java, the whole class and none of its three rows.

89 lines, three arguments, and **all three rows stop at one mechanism PyFiji has not got** —
so [#380](https://github.com/aseeber/PyFiji/issues/380) moves three rows out of `NotBuilt` and
costs `command_survey.MECHANISM_NAMES` exactly one name:

    arg      row                                stops at                    mechanism
    (none)   Plugins > Utilities > Capture       :48 new Robot()            java.awt.Robot
             Screen
    delay    Plugins > Utilities > Capture       :48, ten seconds later     java.awt.Robot
             Delayed...
    image    Plugins > Utilities > Capture       :78 new Robot()            java.awt.Robot
             Image

Findings: `docs/wayfinder/screen-grabber-rows.md`.

**No Fiji was launched, no `jjs` was run and no reference was taken**: every figure here comes
off `docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree under `build/ij1src/`, and this
package's own arithmetic.

THE FINDING: ONE CLASS, ONE DOOR, AND THE ORDER OF TWO STATEMENTS DECIDES WHAT CAN BE ASSERTED
==============================================================================================
`docs/wayfinder/sampled-cells.tsv:18` discharged `Capture Screen`'s coin-flip tier with a
standing instruction for whoever transcribed the class:

> assert the `Robot.createScreenCapture` call and the bounds it is given, not `img.px`: the row
> digests whatever was on the screen.

**That instruction is satisfiable on one of the three rows and on neither of the other two, and
the reason is two statements in the wrong order.** `captureScreen` constructs the Robot
**first** (`:48`) and computes the rectangle **second** (`:49`), so on the two rows that reach it
there is nothing above the refusal to assert — the bounds do not exist yet. `captureImage`
computes the rectangle **first** (`:67-72`) and constructs the Robot **last** (`:78`), so the
whole of its argument is available and `capture_image_bounds` below is the seam that publishes
it. One class, one door, two orders, and the discharge instruction was written against the arm
that cannot honour it.

WHY THIS IS A MECHANISM AND NOT A RULING
========================================
`java.awt.Robot` is named by **exactly one class in the pinned tree**, and it is this one:

    grep -rnE "new Robot|java[.]awt[.]Robot" build/ij1src/ImageJ-1.54p/ij --include=*.java

answers `ij/plugin/ScreenGrabber.java:48` and `:78` over 352 files and nothing else — which is
`docs/wayfinder/the-scope-floor.md` §2's grep re-run for a third door, and the same shape
`java.awt.print.PrinterJob` has one entry over in `ij1/printer.py`. `tools/cause_bounds.py`
already committed that population from the other side: its `the desktop` cause is
*"the pinned tree: the classes reaching java.awt.Robot.createScreenCapture"*, three candidates,
`keeps 3`, `drops 0`, *"There is no non-capturing arm, and the predicate drops nothing"*
(`docs/wayfinder/cause-bounds.tsv:3`).

So this is `NeedsMechanism`'s and not `NO_FAITHFUL_FORM`'s, for `printer.py`'s reason read
across: the row is **buildable** — Qt reads the screen, `tools/capture.py` does it three ways —
and what is absent is a screen read inside `src/pyfiji`, where there is not one of any kind.
`src/pyfiji/painter.py:38` is the standing statement of that absence from the other direction:
the geometry seam exists so that a window is asserted *"with no window and no screenshot"*.
[ADR 0001](../../docs/adr/0001-fidelity-target.md):52 rules screenshot diffing out as the
**fidelity test** and rules nothing about a row whose product is a screenshot; this file is the
first row-side reading of that boundary.

WHAT PyFiji ALREADY DERIVES OF THESE THREE CELLS, AND WHAT IT CANNOT
====================================================================
Every term of all three committed cells except `img.px` is either specimen arithmetic this
package already does or a constant of the image the capture becomes. Derived here rather than
asserted, and `tests/test_screen_grabber_rows.py` §3 re-derives each:

    Capture Image        img.title=s-1.tif    window_manager.get_unique_name("s.tif"), the
                                              one-argument form (WindowManager.java:357-359)
                         img.win=…,154,124    image_window.frame_size(64,64,1.0) on specimen a
                                              **and** frame_size(96,64,1.0) on b — the two
                                              agree because both images are under MIN_WIDTH
    Capture Screen       img.mag=0.75         image_window.initial_mag(2560,1440,2560,1392)
    Capture Delayed...   img.win=…,1946,1140  image_window.frame_size(2560,1440,0.75)

The last two are the finding's other half. `2560x1440` is `GUI.getScreenBounds`, the whole
screen; `2560x1392` is `GUI.getMaxWindowBounds`, the work area with the 48 px taskbar deducted,
and it is the rectangle `ij1/gui.py` already holds. **The two absences in `captureScreen` are two
different rectangles of the same monitor**, and PyFiji has the second and not the first —
`ij1/gui.py`'s own `NOT TRANSCRIBED` list names *"the `getScreenBounds` family"* and this is the
first backlog row to reach it. The family has **six call sites** in the pinned tree
(`IJ.java:2449`, `ImageInfo.java:378`, `JavaProperties.java:118` and `:119`, `Prefs.java:657`,
and `:49` here) and this is the only one that hands the result to a Robot.

`img.px` is the one term no arithmetic reaches, and it is graded already:
`docs/wayfinder/cell-reproducibility.tsv:395-397` records `Capture Screen` and
`Capture Delayed...` as `reproduces=no` under the class of difference `the desktop`, and
`Capture Image` as `reproduces=yes`. That split is not a property of the mechanism — all three
construct a Robot — it is a property of the **rectangle**: two of them digest a whole monitor
whose contents no specimen sets, and the third digests the canvas of the image the specimen
opened. `cause_bounds` records exactly that asymmetry as a miss rather than hiding it:
`missed_labels=Capture Image`, a candidate the Robot predicate keeps and the reference
reproduces anyway.

A STATIC NOTHING WRITES, AND IT IS A SHADOW
===========================================
`:12` is `private static int delay = 10;` and `:32` is `int delay = (int)gd.getNextNumber();`
— a **local** declaration inside `captureDelayed`, shadowing the field for the rest of the
method. So the field is read once (`:28`, the dialog's default) and written **never**: ij1's
delayed capture does not remember the delay you typed, and the next click offers 10 again. Not
in `docs/wayfinder/static-writers.tsv`, which is a table of statics a row *writes*; this one is
the opposite case and had no row to appear under until this file.

`_delay` below is transcribed as the field ij1 declares, with `reset()` beside it for
`compiler.reset`'s reason, and the local at `:32` is transcribed as a local. A tidied
transcription that assigned the field would make the second click of this row differ from ij1's,
which is `CONTEXT.md`'s standing rule about a transcription that improves its target.

THE DIALOG LAYS OUT, AND IT IS THE `zero` MEASURER THAT REFUSES IT
==================================================================
`capture_delayed` reaches `show_dialog` at `:29`, nineteen statements above its refusal, so the
dialog is not below the raise and has to work. Measured under the three measurers
`tests/test_printer.py` established:

    measurer                        verdict
    ij1's own advances, Dialog 12   lays out
    7 px per character              lays out
    0 px for every string           **refuses** — a Panel spanning 2 columns needs 43 px
                                    where they give 38

which is `ij1/printer.py`'s finding inverted. There the two real measurers refused and the zero
one rescued the dialog; here the zero one is the only one that refuses, because this dialog's two
columns are *made of* strings — a sixteen-character label and a numeric field — so zeroing every
string leaves the button row measured against the insets alone. **The verdict depends on the
measurer on this dialog too, and it depends on it in the other direction.** The arm the reference
drove is ij1's own advances (`docs/wayfinder/the-macro-fork.md`), so the row reaches `:48` and
the mechanism it waits on is the Robot rather than the growth pass; `MENU_GAPS`' sentence for
`delay` therefore does not spell `column-growth pass`, which is `printer.NOT_TRANSCRIBED`'s rule
about a sentence matching two patterns.

THE CLICK REFUSES AT ONCE AND THE CLASS DOES NOT, WHICH IS TWO DIFFERENT SENTENCES
==================================================================================
A `MENU_GAPS` label registers `executer.NeedsMechanism`, so **a click never enters this module
at all** — it is answered before the class is constructed, the way `ij1/printer.py`'s two rows
are. Everything below is therefore what the row will do on the day `java.awt.Robot` lands and
what `IJ.runPlugIn("ij.plugin.ScreenGrabber", "delay")` does today, and it is not what
`Plugins ▸ Utilities ▸ Capture Delayed...` costs a user now.

Said out loud because the reference priced the *other* sentence, and two of the three rows do
real work before they stop:

* `delay` spends **ten seconds** — a dialog, ten one-second waits with a status line each
  (`:36-37`), and a beep at `i==8` (`:38`). `command-effects.tsv:396` records `ms_a=10216` and
  `ms_b=10231` against `ms_a=122` for the undelayed row, so the ten seconds are measured and
  not inferred. The beep's guard is `delay>4 && i==delay-2`, which at the default is the
  **ninth** of ten iterations — one second before the capture, not two.
* `image` raises the active window (`:65`) and waits 750 ms in two goes (`:66`, `:76`);
  `ms_a=803` and `ms_b=808` are those two waits and nothing else.

Both are transcribed and both run, because a refusal that skipped them would be a row that
refuses faster than ij1 refuses — and `docs/wayfinder/the-sixth-door.tsv:37` already files the
raise at `:65` as `the raise is incidental`, a statement about this row that is only true if the
raise happens.

NOT TRANSCRIBED, and each because the thing named is absent rather than skipped:

* **`ImageCanvas.hideZoomIndicator`** (`:75`, `:81`; `ImageCanvas.java:1776-1787`). Its body is
  a repaint and a spin: `setPaintPending(true)`, `repaint()`, then up to 500 ms of `IJ.wait(10)`
  polling the paint queue. `ij1/image_canvas.py`'s own docstring rules that out in as many
  words — *"Nothing here imports a toolkit and nothing here paints: `repaint()` is the caller's"*
  — and the class has no `paintPending` at all. **The arm PyFiji takes instead is ij1's own early
  return**: `:1778-1779` returns before touching anything when the whole image is visible, and
  both committed cells are `mag=1` on an unzoomed canvas, so on the measured arm the call is a
  no-op in ij1 too. It is also the only statement between `:72` and `:78` that changes state, and
  it is restored at `:81` after a `catch(Exception e) {}` that a `NotTranscribed` must not enter —
  so leaving it out is what keeps the refusal from stranding a hidden indicator. Its only caller
  in the pinned tree outside `ImageCanvas` is `:75` below, which is three statements above a
  refusal, so transcribing it would be a method no door reaches.
* **`GUI.getScreenBounds(Component)`** (`:49`), above. Below the refusal on this arm — `:48`
  raises first — and declared out of scope by `ij1/gui.py` for the whole family.
* **`java.awt.Robot.createScreenCapture`** (`:50`, `:79`) and `new ImagePlus(String, Image)`
  (`:51`, `:84`). The second is **built** — `image_plus.ImagePlus.from_awt_image` is
  `ImagePlus.java:622-672` — and is named here rather than called because the only argument it
  could be given is the Robot's return value. `awt_image.AwtImage` is decoder output
  ([ADR 0015](../../docs/adr/0015-evidence-for-another-implementation.md)) and has no
  constructor for a raw screen raster, which is the second half of the same absence and is why
  the mechanism is named for the Robot and not for the conversion.
* **`ImagePlus.show`** (`:23`). Built, and unreachable: `imp2` is `None` on every path, because
  each of the three arms either raises above it or — `captureImage` with no image open —
  returns null at `:61`.

ij1'S TWO `catch(Exception e) {}` BLOCKS MAKE BOTH ARMS SILENT, AND THAT IS ij1's ANSWER
========================================================================================
`:47-52` and `:77-80` swallow **every** exception. A JVM that refuses a Robot — headless, or a
policy without `createRobot` — leaves `imp` null at `:53`, `imp2` null at `:86`, and `run`'s
`if (imp2!=null)` at `:22` then does nothing at all: no dialog, no log, no status line. So ij1's
own answer to a machine that cannot read the screen is **silence**, on all three rows. PyFiji's
is a refusal with a named mechanism, which is ADR 0018 §3's divergence taken for the reason it
was taken there: a row that is enabled, clickable and completely silent is worse than a row that
is not there.

The raises below therefore sit **outside** the transcribed `try`, not inside it. A
`NotTranscribed` caught by a transcription of `:52` would reproduce ij1's silence exactly and
would be the one kind of fidelity this project does not want.

ONE STATEMENT, TWO SENTENCES, AND `captureScreen` TAKES AN ARGUMENT ij1's DOES NOT
==================================================================================
Two rows stop at `:48` and they are owed **different** sentences, because what each did on the
way there is the difference between a row that costs nothing and a row that costs ten seconds.
ij1's `captureScreen()` takes no argument and `captureDelayed` reaches it by a plain call at
`:40`, so a faithful transcription would give both rows the undelayed sentence — and
`_refuse`'s whole contract is that the class door and the row door say the same thing.

`capture_screen` therefore takes **one PyFiji-only parameter**, `arg`, defaulting to `""` so
that `captureScreen()`'s own signature still works from outside. It changes no behaviour and
carries no state: `capture_delayed` passes `"delay"` at `:40` and the row's refusal says what
the row did. Declared here rather than hidden, because a transcription that adds a parameter has
diverged whatever its reason.
"""

from __future__ import annotations

from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

# `ij.WindowManager` is **not** imported, and the absence is the point: `getUniqueName` at `:83`
# is below `captureImage`'s refusal, so this module reaches it on no path. The test derives the
# name this row would take through `window_manager` directly, which is where an import that
# nothing calls would have read as a reach that does not exist.

#: `:12` — `private static int delay = 10`, the dialog's default. Read at `:28` and written
#: nowhere: `:32` declares a **local** of the same name. See the module docstring.
_delay = 10


def reset():
    """Not ij1's — one static with no reset in a JVM that restarts, and tests need one.

    `compiler.reset`'s contract. It restores the one thing a click could in principle move, so
    that a test which asserts the dialog's default cannot be reading a previous test's value —
    and the finding above is precisely that no click moves it, which is a claim a reset makes
    falsifiable rather than one it hides.
    """
    global _delay
    _delay = 10


#: One entry per argument, and all three name the same mechanism. Written out per arm rather
#: than shared, because what each row does *before* it gets there is the difference between
#: them and a reader who clicks one of the three wants that difference.
#:
#: **None of the three spells `column-growth pass`**, for `printer.NOT_TRANSCRIBED`'s rule:
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one entry of `command_survey.MECHANISM_NAMES` to match each live refusal,
#: and `delay`'s dialog does reach that raise under a measurer the reference did not use.
NOT_TRANSCRIBED = {
    "": "java.awt.Robot, which ScreenGrabber.captureScreen:48 constructs before it computes "
        "anything at all — the rectangle is read one statement later at :49 and the capture "
        "taken at :50, so the whole of this arm is one screen read with nothing above it. "
        "docs/wayfinder/sampled-cells.tsv:18 discharges the row by asking for the call and the "
        "bounds it is given, and on this arm the bounds do not exist until after the refusal; "
        "they are GUI.getScreenBounds(IJ.getInstance()), a family ij1/gui.py declares out of "
        "scope and a different rectangle from the work area PyFiji does hold",
    "delay": "java.awt.Robot, which ScreenGrabber.captureScreen:48 constructs — and this arm "
             "reaches it ten seconds late, through a Delayed Capture dialog at :27-29, ten "
             "one-second waits with a status line each at :36-37 and a beep at the ninth "
             ":38. Everything above the refusal runs, which is why the reference timed this "
             "row at 10216 ms and 10231 ms against 122 ms for the same capture undelayed",
    "image": "java.awt.Robot, which ScreenGrabber.captureImage:78 constructs after it has "
             "raised the active image window at :65, waited 750 ms at :66 and :76 and computed "
             "the canvas rectangle at :67-72 — so this is the one arm of the three whose "
             "argument exists before the refusal, which is what makes "
             "docs/wayfinder/sampled-cells.tsv:18's discharge satisfiable here and nowhere "
             "else in the class; screen_grabber.capture_image_bounds is the seam that "
             "publishes it",
}


def _refuse(arg: str):
    """One raiser, so the class door and the row door say the same sentence.

    `printer._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value to
    `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside a method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[arg]} yet")


def capture_image_bounds(imp):
    """`captureImage`'s rectangle, ScreenGrabber.java:67-72 — the argument the Robot is given.

    **A function of its own where ij1 has six statements inside one method**, and it is
    `printer.page_setup_dialog`'s seam for `printer.page_setup_dialog`'s reason: the thing this
    ticket can assert is an argument computed two statements above a raise, and an argument
    inside a method that raises cannot be read from outside it.

    Returns `(x, y, width, height)` in screen coordinates, or `None` when the image has no
    window — `:64`'s early return, which is the caller's to take and is returned rather than
    raised here so the caller can spell it as ij1 spells it.

    The arithmetic is ij1's own, and every term of it is a reading PyFiji already makes:

        loc     = win.getLocation()      the frame origin           `image_window.bounds`
        bounds  = ic.getBounds()         the canvas inside it       `canvas_location` plus
                                         the canvas's drawn size    `dst_width`/`dst_height`

    `Rectangle.getBounds()` on an AWT component is `(x, y, width, height)` **relative to the
    parent**, which is what makes `:70-71`'s `loc.x += bounds.x` the translation into screen
    coordinates rather than a second offset. `image_window.ImageWindow.canvas_location` is the
    same `(insets.left+HGAP, insets.top+VGAP)` placement `ImageLayout.moveComponents` makes, so
    the two agree by construction rather than by coincidence.
    """
    win = imp.get_window()                                          # :63
    if win is None:                                                 # :64
        return None
    x, y, _w, _h = win.bounds()                                     # :67
    ic = win.get_canvas()                                           # :68
    # `:69` — `ic.getBounds()`. The canvas's origin inside the frame is the window's to report
    # and its size is the canvas's own, which is the split `image_canvas.ImageCanvas`'s
    # docstring draws between the two objects.
    bx, by = win.canvas_location()
    return (x + bx, y + by, ic.dst_width, ic.dst_height)            # :70-72


class ScreenGrabber:
    """ScreenGrabber, ScreenGrabber.java:11-89. A plain `PlugIn`, three arguments, and the
    only class in the pinned tree that constructs a `java.awt.Robot`. (**Constructs**, not
    *names*: `:5` is `import java.awt.*`, so the fully-qualified name appears nowhere in the
    file and the grep that finds it is `new Robot`.)

    ij1's own class comment (`:7-10`) is a compatibility note — *"these commands may not work
    on Linux if windows translucency or special effects are enabled"* — and it is the only
    place in the class that admits the screen read can fail. What it does not say is that the
    failure is silent; the module docstring measures that off the two `catch` blocks.
    """

    def run(self, arg):
        """run(String), ScreenGrabber.java:14-24 — the three-arm fork and the show below it.

        **Four arguments reach three arms**: `"image"` and `"flatten"` share `captureImage`
        (`:16`), and `"flatten"` is not a menu row — `docs/wayfinder/command-inventory.tsv`
        has three `ij.plugin.ScreenGrabber` entries and none of them carries it. It is reachable
        from `IJ.run("Capture Image")`'s sibling door only, which is why `LABELS` below has
        three keys and this fork has four.

        The `else` at `:20` is what makes the empty argument the screen arm: `Capture Screen`'s
        props entry is a bare class name (`IJ_Props.txt:409`), so `Executer` hands it `""`.
        """
        imp2 = None                                                 # :15
        if arg in ("image", "flatten"):                             # :16
            imp2 = self.capture_image()                             # :17
        elif arg == "delay":                                        # :18
            imp2 = self.capture_delayed()                           # :19
        else:                                                       # :20
            imp2 = self.capture_screen()                            # :21
        # `:22-23` — `if (imp2!=null) imp2.show()`. Unreachable: each arm above either raises
        # or returns null, and `captureImage` with no image open is the one that returns.
        if imp2 is not None:                                        # :22
            imp2.show()                                             # :23

    def capture_delayed(self):
        """captureDelayed, ScreenGrabber.java:26-41 — a dialog, a countdown and a beep.

        Everything here runs; the refusal is the `capture_screen()` at `:40`. The two clamps
        are ij1's and are transcribed as ij1 spells them: a negative delay abandons the row
        (`:33`) and anything over a minute is cut to 60 (`:34`), so the loop is bounded by the
        clamp and not by the widget — `addNumericField` accepts any number.

        `delay` here is `:32`'s **local**, which shadows the module's `_delay` for the rest of
        the method. See the module docstring: the field is never written, so a second click
        offers 10 again whatever the first one typed.

        `IJ.showStatus` at `:37` counts from **1** (`i+1`) while the beep at `:38` counts from
        0, so the status line and the beep's guard are one apart — at the default the line
        reads `Delayed capture: 9/10` on the iteration that beeps.
        """
        gd = GenericDialog("Delayed Capture")                       # :27
        gd.add_numeric_field("Delay (seconds):", _delay, 0)         # :28
        gd.show_dialog()                                            # :29
        if gd.was_canceled:                                         # :30
            return None                                            # :31
        delay = int(gd.get_next_number())                           # :32
        if delay < 0:                                               # :33
            return None
        if delay > 60:                                              # :34
            delay = 60
        for i in range(delay):                                      # :35
            IJ.wait(1000)                                           # :36
            IJ.show_status(f"Delayed capture: {i + 1}/{delay}")     # :37
            if delay > 4 and i == delay - 2:                        # :38
                IJ.beep()
        # `:40` is `return captureScreen()`, and the argument below is **PyFiji's, not ij1's**
        # — see the module docstring's last section. Two rows stop at one statement and are
        # owed two sentences, and this is how the one that cost ten seconds says so. No bare
        # `# :40` on the statement itself, because `tools/line_citations.py` would then be
        # asked to find `delay` on that line of ij1's file, where it is not: it caught exactly
        # that on the first run of this module, which is the tool working.
        return self.capture_screen("delay")

    def capture_screen(self, arg=""):
        """captureScreen, ScreenGrabber.java:45-54 — the whole method is the mechanism.

        `:46` declares the result null and `:48` is the first statement inside the try, so
        there is no arm of this method that does not construct a Robot. That is what
        `cause_bounds`' predicate says from the other side — *"There is no non-capturing arm,
        and the predicate drops nothing"* — and it is why this refusal is the whole body
        rather than a statement inside one.

        `:49`'s rectangle is the **screen** containing the ImageJ window, not the work area:
        the committed cells record a 2560x1440 capture on a desktop whose
        `GUI.getMaxWindowBounds` is 2560x1392, so the 48 px taskbar is inside the picture. The
        two rows that reach here would then make a 2560x1440 RGB image, which
        `image_window.initial_mag` fits at 0.75 into a 1946x1140 frame — both figures the
        cells carry, and both derivable here without a Robot. `tests/test_screen_grabber_rows.py`
        §3 does the derivation; this method cannot, because it has nothing to derive them from
        until `:49` runs.

        **`arg` is PyFiji's and ij1's signature is empty**, which the module docstring's last
        section states as a divergence rather than leaving implicit. It selects which of the two
        sentences this one statement raises and does nothing else; the default is the undelayed
        row's, so `ScreenGrabber().capture_screen()` — ij1's own public spelling — is unchanged.
        """
        _refuse(arg)                                                # :48

    def capture_image(self):
        """captureImage, ScreenGrabber.java:57-87 — the arm whose argument exists first.

        Runs `:58-72`, then raises at `:78`. The five statements between the rectangle and the
        Robot are `:73-76`: two null declarations, the `hideZoomIndicator` the module docstring
        names, and the second wait. The wait is transcribed and the hide is not, which is the
        only place in this class where the two halves of a statement pair come apart —
        `ic.hideZoomIndicator(wasHidden)` at `:81` is the restore, and a refusal that took the
        first half without the second would leave a canvas hiding its indicator for ever.

        **`IJ.get_image()` is PyFiji's declared divergence and it is load-bearing here.** ij1's
        `:58` ends the JVM when there is no image and no ImageJ instance (`IJ.java:1806-1816`);
        PyFiji returns `None` and this method takes `:59-61`'s arm, which is `IJ.noImage()` and
        a null return — so the no-image click shows `There are no images open` and never reaches
        the mechanism. That is the one state in which a row of this class answers without
        refusing, and `ij1/ij.py`'s `get_image` docstring is where the divergence is argued.
        """
        imp = IJ.get_image()                                        # :58
        if imp is None:                                             # :59
            # ij1 calls `IJ.noImage()` at `:60`; `IJ.get_image` has already shown it here, for
            # the reason its own docstring gives — the dialog and the abort are what the
            # `System.exit` arm carried and PyFiji's `None` return carries instead.
            return None                                             # :61
        win = imp.get_window()                                      # :63
        if win is None:                                             # :64
            return None
        win.to_front()                                              # :65
        IJ.wait(500)                                                # :66
        # `:67-72` — the rectangle, in `capture_image_bounds` above so a test can read it.
        capture_image_bounds(imp)
        # `:73-74` are `imp2` and `img`, both null, and both are the Robot's product.
        # `:75` is `ic.hideZoomIndicator(true)` — named in the module docstring, not called.
        IJ.wait(250)                                                # :76
        _refuse("image")                                            # :78
        # `:79-86` — the capture, `:81`'s restore, `WindowManager.getUniqueName(imp.getTitle())`
        # at `:83` and the `ImagePlus` at `:84`. The unique name is the one term of this cell
        # PyFiji can produce with no Robot at all: `window_manager.get_unique_name("s.tif")`
        # answers `s-1.tif`, which is what both committed cells record as `img.title`.


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: Every label this class answers, keyed to the argument the command table sends. Read off
#: `IJ_Props.txt:409-411`, where `Capture Screen`'s entry is a bare class name and so carries
#: the empty argument.
#:
#: **`<popup> > Capture Screen ` is not here and is not this class's row.** The macro file's own
#: trailing space makes it a different label with no command-table entry
#: (`docs/wayfinder/command-inventory.md:402-406`), answered by `macro_installer` through the
#: interpreter gap; claiming it here would take a row off a module that already refuses it.
#:
#: **Not `MENU_ROWS`**, and there is no `MENU_COMMAND` either: `MENU_ROWS` is the table of
#: labels a click *runs*, and none of these does. `printer.py` and `profiler.py` are the
#: precedents for a class whose unbuilt rows are `MENU_GAPS` and absent from `MENU_ROWS`
#: entirely.
LABELS = {
    "Capture Screen": "",               # IJ_Props.txt:409 utilities08, with the [G] shortcut
    "Capture Delayed...": "delay",      # IJ_Props.txt:410 utilities09
    "Capture Image": "image",           # IJ_Props.txt:411 utilities10
}

#: All three rows, and one mechanism. Derived from `NOT_TRANSCRIBED` through `LABELS` rather
#: than typed again, so a sentence edited in one place cannot be stale in the other.
MENU_GAPS = {label: NOT_TRANSCRIBED[arg] for label, arg in LABELS.items()}
