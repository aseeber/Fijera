"""TRANSCRIPTION — ij/plugin/ScreenGrabber.java, the whole class and all three of its rows.

89 lines, three arguments, and all three rows ran at
[#599](https://github.com/aseeber/PyFiji/issues/599), which retires the
`java.awt.Robot` entry of `command_survey.MECHANISM_NAMES` — the only entry that table
ever held whose absence was a **capability of this desktop** rather than a line somebody
could add:

    arg      row                                 what it captures          cell
    (none)   Plugins > Utilities > Capture       GUI.getScreenBounds       command-effects.tsv:395
             Screen                              (the whole monitor)
    delay    Plugins > Utilities > Capture       the same, ten seconds     :396
             Delayed...                          later
    image    Plugins > Utilities > Capture       the active window's       :397
             Image                               canvas rectangle

Findings: `docs/wayfinder/screen-grabber-rows.md`.

**No Fiji was launched, no screen was captured by any test, and no reference was taken**:
every figure here comes off `docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree
under `build/ij1src/`, and this package's own arithmetic. `docs/agents/measuring.md`'s
`desktop` lock was never taken, which is the whole reason the grading below is of *the
call and the bounds it is given* rather than of a picture.

THE ROW IS GRADED BY ITS ARGUMENT, AND THE REFERENCE SAID SO FIRST
==================================================================
`docs/wayfinder/sampled-cells.tsv:18` discharged `Capture Screen`'s coin-flip tier with a
standing instruction for whoever built the class:

> assert the `Robot.createScreenCapture` call and the bounds it is given, not `img.px`: the
> row digests whatever was on the screen.

That instruction is now honoured on all three rows and it is honoured by **two different
seams**, which is the shape #380 could not see from in front of the refusal:

* `captureImage`'s rectangle is arithmetic this package already did — the window's origin
  plus the canvas's origin inside it, at the canvas's drawn size — and `capture_image_bounds`
  below has published it since #380.
* `captureScreen`'s rectangle is a **screen measurement**, `GUI.getScreenBounds(Component)`,
  and nothing in `ij1/` could take one. `gui.screen_bounds` is the seam #599 built for it,
  beside the `max_window_bounds` that has been there since #326.

So the two arms of one class needed a rectangle each and only one of the two was ever a
question about PyFiji's own geometry. #380's module docstring read the asymmetry off the
*order of two statements* — `captureScreen` constructs the Robot at `:48` before it reads
its rectangle at `:49`, and `captureImage` reads its rectangle at `:67-72` before it
constructs one at `:78` — and concluded that the discharge was satisfiable on one arm only.
That reading was right about the refusal and wrong about the work: what made the screen arm
unassertable was not the statement order but the **absent rectangle**, and the statement
order is why nobody could tell the two apart while the row refused.

TWO RECTANGLES OF ONE MONITOR, AND THE 48 PIXELS BETWEEN THEM ARE IN THE PICTURE
================================================================================
`GUI.getScreenBounds(Component)` and `GUI.getMaxWindowBounds(Component)` are **one method
in ij1** — `getScreenBounds(component, accountForInsets)` with the flag false and true
(`GUI.java:80-88`, `:94-96`, `:106-108`) — and two seams here, because Qt spells them as
two calls (`QScreen.geometry()` and `QScreen.availableGeometry()`) rather than as one call
with a flag. On ADR 0001's desktop they answer `0,0 2560x1440` and `0,0 2560x1392`; the 48
px between them is the Windows taskbar.

`command-effects.tsv:395` records the screenshot as `img.w=2560 img.h=1440`, so the taskbar
is **inside** the captured picture, and a row built on the work area PyFiji already held
would have cropped it off and been wrong by exactly one taskbar. `ij1/gui.py`'s own
`NOT TRANSCRIBED` list named *"the `getScreenBounds` family"* from the day that module was
written; this is the ticket that took one overload of it, and the list lost the line rather
than a clause because the four overloads it does not hold are still absent —
`ij1/image_info.py`'s entry for `ImageInfo.java:378` carries what that costs the one other
caller in this tree, which passes the **image** window where `:49` passes the main one.

WHAT THE CELLS RECORD THAT THIS PORT DERIVES, AND THE ONE TERM IT WILL NOT ASSERT
=================================================================================
Every term of all three committed cells except `img.px` is specimen arithmetic this package
already does or a constant of the image the capture becomes. `tests/test_screen_grabber_rows.py`
§3 re-derives each rather than restating it:

    Capture Image        img.title=s-1.tif    window_manager.get_unique_name("s.tif"), the
                                              one-argument form (WindowManager.java:357-359)
                         img.win=...,154,124  image_window.frame_size(64,64,1.0) on specimen a
                                              **and** frame_size(96,64,1.0) on b — the two
                                              agree because both images are under MIN_WIDTH
    Capture Screen       img.mag=0.75         image_window.initial_mag(2560,1440,2560,1392)
    Capture Delayed...   img.win=...,1946,1140 image_window.frame_size(2560,1440,0.75)
    all three            img.bd=24            awt_image.from_screen_capture's TYPE_INT_RGB,
                         img.lut=direct       through ImagePlus.from_awt_image's :657-661

`img.px` stays unasserted, and that is a ruling rather than a gap:
`docs/wayfinder/cell-reproducibility.tsv:395-397` records `Capture Screen` and
`Capture Delayed...` as `reproduces=no` under the class of difference `the desktop`, and
`Capture Image` as `reproduces=yes`. That split is not a property of the mechanism — all
three construct a Robot — it is a property of the **rectangle**: two of them digest a whole
monitor whose contents no specimen sets, and the third digests the canvas of the image the
specimen opened. `tools/cause_bounds.py` records exactly that asymmetry as a miss rather
than hiding it (`missed_labels=Capture Image`), and it is still a miss: a predicate over
the class keeps a row the reference reproduces.

THE PARAMETER PyFiji ADDED IS RETIRED BY THE PAYMENT, WHICH IS WHAT A REFUSAL COSTS
===================================================================================
#380's `capture_screen` took **one PyFiji-only parameter**, `arg`, and it existed for one
reason: two rows stop at `:48` and were owed two *different* refusal sentences, because
what each did on the way there — nothing, or ten seconds — is the difference between them.
ij1's `captureScreen()` takes no argument, so a literal transcription would have given
`Capture Delayed...` the undelayed row's sentence.

With the mechanism paid there are no sentences, and the divergence goes with them: the
signature below is ij1's again. **That is the first divergence in this tree whose whole
cause was a refusal**, and it is worth saying out loud, because it is an argument about
what a refusal costs that nothing could have made while the refusal stood — a `NotTranscribed`
is not free even when it is honest, and here it bought a parameter in a public signature
that outlived nothing.

THE ZOOM INDICATOR IS NO LONGER *NOT TRANSCRIBED*, AND ij1's OWN EARLY RETURN IS WHY
=====================================================================================
`:75` and `:81` hide the canvas's zoom indicator and restore it, and #380 named the pair in
its `NOT TRANSCRIBED` list and called neither. That was right while the row stopped between
them; it is wrong now, because `:81` is the **restore** and a row that took the first half
without the second would strand a canvas hiding its indicator for ever.

`image_canvas.ImageCanvas.hide_zoom_indicator` is the transcription and both sites below
call it. What makes it possible in a module whose docstring says *"nothing here paints"* is
ij1's own guard: `ImageCanvas.java:1778-1779` returns before touching anything unless the
source rectangle is **smaller** than the image, which is to say unless the canvas is zoomed
in. Both committed cells of `Capture Image` are `mag=1` on a canvas showing the whole image,
so on the measured arm those two statements are a pair of no-ops in ij1 too.

What is still absent is one statement further down and is named there rather than here —
`ImageCanvas.setPaintPending` and the 500 ms spin that follows it, which that method declines
on the arm a zoomed canvas reaches. No cell in this reference records a zoomed canvas.

ij1'S TWO `catch(Exception e) {}` BLOCKS ARE TRANSCRIBED AND LET PyFiji's OWN THROUGH
=====================================================================================
`:47-52` and `:77-80` swallow **every** exception. A JVM that refuses a Robot — headless,
or a policy without `createRobot` — leaves `imp` null at `:53`, `imp2` null at `:86`, and
`run`'s `if (imp2!=null)` at `:22` then does nothing at all: no dialog, no log, no status
line. So ij1's own answer to a machine that cannot read the screen is **silence**, on all
three rows.

Both blocks are transcribed below, and both re-raise **two** exception types before they
reach ij1's `except`:

* `NotTranscribed`, which is ADR 0018 §3's divergence kept for the reason it was taken — a
  `NotTranscribed` caught here would reproduce ij1's silence exactly and would be the one
  kind of fidelity this project does not want, a row that is enabled, clickable and
  completely silent.
* `RuntimeError`, which is the harder one to see and is why it is written down rather than
  left to the first `except`. **Both seams this method touches signal *the application was
  never wired up* with a `RuntimeError` and not with a shortfall**: `gui.screen_bounds`
  raises one when `ui/main_window` has not installed a listener (`max_window_bounds`'
  arrangement, and its wording), and `ui/screen_grabber._wait` raises one when a `Marshal`
  emit reached nobody. Neither is a thing ij1 has an opinion about, and swallowing either
  would turn a misconfigured session — or a test that forgot a fixture — into a row that
  silently does nothing, which is the exact failure ij1's own `catch` is being transcribed
  *despite* rather than because of.

Every *other* exception is swallowed as ij1 swallows it, which is what keeps a Qt screen
read that fails on a real machine from being louder than an AWT one that fails.

A STATIC NOTHING WRITES, AND IT IS A SHADOW
===========================================
`:12` is `private static int delay = 10;` and `:32` is `int delay = (int)gd.getNextNumber();`
— a **local** declaration inside `captureDelayed`, shadowing the field for the rest of the
method. So the field is read once (`:28`, the dialog's default) and written **never**: ij1's
delayed capture does not remember the delay you typed, and the next click offers 10 again.
Not in `docs/wayfinder/static-writers.tsv`, which is a table of statics a row *writes*; this
one is the opposite case and had no row to appear under until #380's file.

`_delay` below is transcribed as the field ij1 declares, with `reset()` beside it for
`compiler.reset`'s reason, and the local at `:32` is transcribed as a local. A tidied
transcription that assigned the field would make the second click of this row differ from
ij1's, which is `CONTEXT.md`'s standing rule about a transcription that improves its target.

NOT TRANSCRIBED, and each because the thing named is absent rather than skipped:

* **`ImageCanvas.setPaintPending` and its 500 ms spin** (`ImageCanvas.java:1781-1786`),
  declined inside `image_canvas.hide_zoom_indicator` rather than here — which is where the
  absence is, and is `clipboard.MENU_GAPS`' rule about declining a mechanism inside the
  method that needs it rather than in front of the row.
* **The four `GUI.getScreenBounds` overloads this package does not hold** — the two that
  take a `Point` and the two that shrink by insets. `ij1/gui.py` carries that list.
"""

from __future__ import annotations

from pyfiji.ij1 import gui
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `:12` — `private static int delay = 10`, the dialog's default. Read at `:28` and written
#: nowhere: `:32` declares a **local** of the same name. See the module docstring.
_delay = 10

#: The `java.awt.Robot` `:48` and `:78` construct, or `None`. `ui/screen_grabber.install`
#: fills it in; `ij1/clipboard.system_clipboard` is the arrangement and its paragraph applies
#: here unchanged — `ij1/` may name no Qt class (ADR 0002), so the *decision* to read the
#: screen stays here and the read itself is `ui/`'s.
#:
#: **An object with one method rather than a callable**, which is `clipboard._Board`'s shape
#: and for its reason: a test installs one of its own by assignment, and what the tests of
#: this module install is a recorder of the rectangles it was asked for. No test here reads
#: the real screen (`docs/agents/measuring.md`); `tests/test_screen_grabber_rows.py` says so
#: in as many words and asserts it.
robot = None


def reset():
    """Not ij1's — one static with no reset in a JVM that restarts, and tests need one.

    `compiler.reset`'s contract. It restores the one thing a click could in principle move,
    so that a test which asserts the dialog's default cannot be reading a previous test's
    value — and #380's finding is precisely that no click moves it, which is a claim a reset
    makes falsifiable rather than one it hides.
    """
    global _delay
    _delay = 10


def new_robot():
    """`new Robot()` — ScreenGrabber.java:48 and :78, the only two in the pinned tree.

    `grep -rnE "new Robot|java[.]awt[.]Robot" build/ij1src/ImageJ-1.54p/ij --include=*.java`
    answers those two lines over 352 files and nothing else, which is why `java.awt.Robot`
    could be declared a mechanism with its whole reach known in advance and why it could be
    retired by one ticket. `tests/test_screen_grabber_rows.py` re-greps rather than quoting.

    Returns the object `ui/screen_grabber` installed. Raises where nobody installed one,
    which is a session with no toolkit — a test that wants no screen simply never installs,
    and `ij1/clipboard.setup` is the same door with the same answer.
    """
    if robot is None:                                           # :48
        raise NotTranscribed(
            "a screen read: java.awt.Robot is ScreenGrabber.java:48's and :78's, and "
            "screen_grabber.robot is the seam ui/screen_grabber fills in -- the same "
            "arrangement clipboard.system_clipboard has, because ij1/ may name no Qt class")
    return robot


def capture_image_bounds(imp):
    """`captureImage`'s rectangle, ScreenGrabber.java:67-72 — the argument the Robot is given.

    **A function of its own where ij1 has six statements inside one method**, and #380 split
    it out so that the argument could be read from outside a method that then raised. The
    raise has gone and the seam has not, because what it publishes is what
    `docs/wayfinder/sampled-cells.tsv:18` grades this row by — the bounds, not the picture —
    and a test that drove the whole method would be asserting them through a screen read it
    is not allowed to take.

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
        from `IJ.run("Capture Image")`'s sibling door only, which is why `MENU_ROWS` below has
        three keys and this fork has four.

        The `else` at `:20` is what makes the empty argument the screen arm: `Capture Screen`'s
        props entry is a bare class name (`IJ_Props.txt:409`), so `Executer` hands it `""`.

        **`:22`'s guard is live on three paths and #380 could reach none of them**, which is
        what a row running changes about a transcribed `if`: `captureImage` returns null with
        no image open and with a window-less image, `captureDelayed` returns null on cancel
        and on a negative delay, and either arm returns null when ij1's `catch` swallowed the
        screen read. All five leave the click silent and none of them raises.
        """
        imp2 = None                                                 # :15
        if arg in ("image", "flatten"):                             # :16
            imp2 = self.capture_image()                             # :17
        elif arg == "delay":                                        # :18
            imp2 = self.capture_delayed()                           # :19
        else:                                                       # :20
            imp2 = self.capture_screen()                            # :21
        if imp2 is not None:                                        # :22
            imp2.show()                                             # :23

    def capture_delayed(self):
        """captureDelayed, ScreenGrabber.java:26-41 — a dialog, a countdown and a beep.

        The two clamps are ij1's and are transcribed as ij1 spells them: a negative delay
        abandons the row (`:33`) and anything over a minute is cut to 60 (`:34`), so the loop
        is bounded by the clamp and not by the widget — `addNumericField` accepts any number.

        `delay` here is `:32`'s **local**, which shadows the module's `_delay` for the rest of
        the method. See the module docstring: the field is never written, so a second click
        offers 10 again whatever the first one typed.

        `IJ.showStatus` at `:37` counts from **1** (`i+1`) while the beep at `:38` counts from
        0, so the status line and the beep's guard are one apart — at the default the line
        reads `Delayed capture: 9/10` on the iteration that beeps.

        **The ten seconds are real and are the row**: `command-effects.tsv:396` times this at
        `ms_a=10216` and `ms_b=10231` against `122` for the same capture undelayed, and
        `IJ.wait` here is the sleeping one. A suite that proved the countdown by waiting ten
        seconds per assertion would be measuring the clock, so the tests replace `IJ.wait`
        with its own recording half rather than shortening the loop.
        """
        gd = GenericDialog("Delayed Capture")                       # :27
        gd.add_numeric_field("Delay (seconds):", _delay, 0)         # :28
        gd.show_dialog()                                            # :29
        if gd.was_canceled:                                         # :30
            return None                                             # :31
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
        return self.capture_screen()                                # :40

    def capture_screen(self):
        """captureScreen, ScreenGrabber.java:45-54 — one screen read and a 2560x1440 image.

        `:49`'s rectangle is the **screen** containing the ImageJ window, not the work area:
        the committed cells record a 2560x1440 capture on a desktop whose
        `GUI.getMaxWindowBounds` is 2560x1392, so the 48 px taskbar is inside the picture. The
        resulting image is 24-bit RGB (`awt_image.from_screen_capture`), which
        `image_window.initial_mag` fits at 0.75 into a 1946x1140 frame — both figures the
        cells carry and both derivable with no screen read at all.

        **`arg` is gone and the signature is ij1's again.** #380 gave this method one
        PyFiji-only parameter so that the two rows stopping at `:48` could be owed two
        different refusal sentences; with the mechanism paid there are no sentences. See the
        module docstring — it is the one divergence in this tree whose whole cause was a
        refusal.

        The two re-raises above ij1's `catch` are PyFiji's and the module docstring argues
        them: ij1 answers a refused Robot with silence and this port answers it by name.
        """
        imp = None                                                  # :46
        try:                                                        # :47
            device = new_robot()                                    # :48
            r = gui.screen_bounds()                                 # :49
            img = device.create_screen_capture(r)                   # :50
            if img is not None:                                     # :51
                imp = ImagePlus.from_awt_image("Screenshot", img)
        except (NotTranscribed, RuntimeError):
            raise
        except Exception:                                           # :52
            pass
        return imp                                                  # :53

    def capture_image(self):
        """captureImage, ScreenGrabber.java:57-87 — the active window's canvas, as a picture.

        **`IJ.get_image()` is PyFiji's declared divergence and it is load-bearing here.** ij1's
        `:58` ends the JVM when there is no image and no ImageJ instance (`IJ.java:1806-1816`);
        PyFiji returns `None` and this method takes `:59-61`'s arm, which is `IJ.noImage()` and
        a null return — so the no-image click shows `There are no images open` and never reads
        the screen. `ij1/ij.py`'s `get_image` docstring is where the divergence is argued.

        `:75` and `:81` are the zoom indicator's hide and restore, and they are a *pair*: the
        restore is given `wasHidden`, the flag's previous value, so a canvas that was already
        hiding its indicator keeps hiding it. `image_canvas.hide_zoom_indicator` transcribes
        ij1's early return and declines the repaint-and-spin, which is reachable only from a
        zoomed canvas — see the module docstring.

        `:83`'s `getUniqueName` is the **one-argument** form, which passes null for the image
        and therefore always strips a trailing `-N` (`WindowManager.java:357-359`). On the
        specimen's `s.tif` it answers `s-1.tif`, which is what both committed cells record as
        `img.title`.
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
        # `:67-72` — the rectangle, in `capture_image_bounds` above so a test can read it
        # without taking a screen read it is not allowed to take.
        r = capture_image_bounds(imp)
        imp2 = None                                                 # :73
        img = None                                                  # :74
        ic = win.get_canvas()
        was_hidden = ic.hide_zoom_indicator(True)                   # :75
        IJ.wait(250)                                                # :76
        try:                                                        # :77
            device = new_robot()                                    # :78
            img = device.create_screen_capture(r)                   # :79
        except (NotTranscribed, RuntimeError):
            raise
        except Exception:                                           # :80
            pass
        ic.hide_zoom_indicator(was_hidden)                          # :81
        if img is not None:                                         # :82
            # `:83` — `imp.getTitle()` is a property here (`ImagePlus.title`), which is
            # ADR 0007's spelling for an ij1 getter over a plain field.
            title = WindowManager.get_unique_name(imp.title)        # :83
            imp2 = ImagePlus.from_awt_image(title, img)             # :84
        return imp2                                                 # :86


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
#: **`MENU_ROWS` since [#599](https://github.com/aseeber/PyFiji/issues/599)**, where #380 had
#: `LABELS` and no `MENU_ROWS` at all: the table of labels a click *runs* was empty while the
#: whole class refused, and `printer.py` and `profiler.py` are still the precedents for that
#: shape. All three moved at once because all three stop at one mechanism.
MENU_ROWS = {
    "Capture Screen": "",               # IJ_Props.txt:409 utilities08, with the [G] shortcut
    "Capture Delayed...": "delay",      # IJ_Props.txt:410 utilities09
    "Capture Image": "image",           # IJ_Props.txt:411 utilities10
}

MENU_COMMAND = ScreenGrabber

#: All three of `MENU_ROWS`, which is `executer.ROW_DECLARATIONS`' `BUILT_LABELS` paragraph.
#:
#: Equal to `MENU_ROWS` for `gel_analyzer.BUILT_LABELS`' reason — *what puts a label here is
#: that the click the reference recorded completes* — and trivially so, since `MENU_GAPS`
#: below is empty and this tuple has nothing to exclude.
#:
#: **All three carry a refusal inside them and all three are built**, which is that same
#: declaration's second rule read three times over. Two of the refusals are states no
#: committed cell records: a session with no toolkit (`new_robot`) and a zoomed canvas
#: (`image_canvas.hide_zoom_indicator`). Both are reachable, both are counted by
#: `port_barrier` as refusing defs, and neither is on the arm the reference drove.
BUILT_LABELS = ("Capture Screen", "Capture Delayed...", "Capture Image")

#: **Empty since [#599](https://github.com/aseeber/PyFiji/issues/599)**, and kept rather than
#: deleted for `clipboard.MENU_GAPS`' reason: `executer.ROW_DECLARATIONS` reads the name off
#: every command module, and an absent table and an empty one say different things to a
#: reader — the first that nobody has asked, the second that somebody asked and the answer is
#: none. All three entries left together, because all three named `java.awt.Robot`.
MENU_GAPS = {}
