"""TRANSCRIPTION — ij/plugin/frame/LineWidthAdjuster.java, `Image ▸ Adjust ▸ Line Width... `.

222 lines, one row, and until [#406](https://github.com/aseeber/PyFiji/issues/406) **the
refusal was at statement one**: this class's `run` is its constructor and the constructor opens
`super("Line Width")`, a `ij.plugin.frame.PlugInFrame` (`PlugInFrame.java:8,12-25`). So
[#316](https://github.com/aseeber/PyFiji/issues/316) filed the row under *a non-image top-level
window* and added no vocabulary; #406 built that mechanism — `ui/plug_in_frame.py` — and this
is the first of its 25 labels to come back. Findings: `docs/wayfinder/adjust-rows.md`,
`docs/wayfinder/non-image-windows.md`.

    Image ▸ Adjust ▸ Line Width...     ij.plugin.frame.LineWidthAdjuster    IJ_Props.txt:128
                                                                           adjust08

**THE LABEL ENDS IN A SPACE AND THAT IS ij1 DISAMBIGUATING ITSELF.** `adjust08` is
`"Line Width... ,ij.plugin.frame.LineWidthAdjuster"` and `options09` is
`"Line Width...,ij.plugin.Options("line")"` — two rows, two classes, two submenus, and the
only thing keeping them apart in `Menus`' command table is the trailing blank
(`IJ_Props.txt:128` against `:106`). `command-inventory.tsv` records `trailing=yes` on this
one and nothing on the other, and `MENU_ROWS` below keys on the label **with** the space for
exactly that reason: drop it and this module claims `Edit ▸ Options ▸ Line Width...`, which
`ij.plugin.Options` already answers — and `executer.MisdeclaredRows` is what would say so.

WHAT THE COMMITTED CELL SAYS, AND HOW IT DIFFERS FROM THE OTHER FRAME'S
========================================================================
`command-effects.tsv:162` records `wins=Results|Line Width` on both specimens, `OK`, 54 ms
and 48 ms, and **no preference at all**. `Monitor Memory...` (`:394`) records the mirror
image: `prefs=(+.memory.loc=1152,318)` and **no window**. One class per cell, one pair of
outcomes, and the difference is entirely *whether the click returns*.

`MemoryMonitor`'s constructor ends in `while (!done) {...}` (`MemoryMonitor.java:64-70`), so
the sweep had to shut that window before it could read anything — and shutting it ran
`PlugInFrame.close`, which is where `Prefs.saveLocation` lives. This constructor's last
statements are `thread.start()` and `addKeyListener` (`:80-83`), both of which return at
once, so the click was over while the window was still up: the census read
`WindowManager.getNonImageTitles()` with `Line Width` in it and `IJ_Prefs.txt` without
`.line.loc`. The team's own file has neither key — `docs/wayfinder/ij-prefs-fixture.txt`
carries no `.line.loc` line — which is the same fact from the other side, since `:158`'s
`Prefs.saveLocation(LOC_KEY, getLocation())` has never been reached on that desktop.

So two rows in this tree wait on the same mechanism and their cells share **no** moved key.
A reading that took either one as *what a PlugInFrame does to the observable* would be wrong
about the other. And the cell this row is now graded against is the narrowest one a window can
produce: `ij1/window_manager.get_non_image_titles` is the method `wins=` is literally made of,
so a test asserts the string and not a shape.

**The window's title is `Line Width`, not the row's label.** `:30`'s `super("Line Width")`
has no ellipsis and no trailing space, which is what `wins=Results|Line Width` is quoting.

THE INSTANCE TEST HAPPENS AFTER THE FRAME IN ij1 AND BEFORE IT HERE
===================================================================
ij1's order is `super("Line Width")` at `:30` and only then `if (instance!=null) {toFront;
return;}` at `:31-34` — so a **second** click on the row builds a whole `java.awt.Frame` and
abandons it unshown and unregistered. That is reproducible waste rather than a hazard, and
this port declines to reproduce it: `run` below tests `instance` first. The divergence is
safe for a reason that can be checked rather than argued — the abandoned frame is never
`show()`n, never reaches `WindowManager.addWindow` and never gets a title on screen, so
nothing a reference can record distinguishes the two orders. `command-effects.tsv` drives each
row **once** per specimen, so it has no second-click cell either way; `cell-reproducibility.tsv`
is the file that would, and its `run_one_digest` for this row is the null digest.

TWO METHODS CALLED `run`, AND PYTHON CAN HAVE ONE
==================================================
`LineWidthAdjuster` implements `Runnable` as well as `PlugIn`, so `:107-119`'s `run()` and
`PlugInFrame.java:27-28`'s `run(String)` are both on the object. Java picks by signature and
**the click reaches the empty one**. Python cannot hold both names, so the door keeps the
name — `Executer` calls `run(arg)` — and the `Runnable` half is not here at all: it is
`ui/line_width_adjuster.LineWidthAdjusterWindow._worker`, which is where both of its wakers
are. See that module for why the thread lives on the widget's side of the seam.

WHAT IS NOT TRANSCRIBED
=======================
* **`Prefs.getLocation(LOC_KEY)` / `Prefs.saveLocation`** (`:73-75`, `:158`). Neither is
  called here, so the window is centred on every open and remembers nothing. The cell says
  this costs nothing *here*: `.line.loc` is absent from the team's `IJ_Prefs.txt` because
  Fiji has never reached `:158` on that desktop either, so the reference and this port
  agree on the file's contents and disagree on why.

  > **The disagreement showed exactly where this bullet said it would**
  > ([#657](https://github.com/aseeber/PyFiji/issues/657)). `Monitor Memory...`'s cell is
  > `prefs=(+.memory.loc=1152,318)` — a key the reference's own launch *did* write — so
  > that row could not be landed without `Prefs.getLocation`/`saveLocation`, and it built
  > them. The clause this bullet opened with (*"there is no location family in this port
  > at all"*) has therefore been false since that landing; what is absent is this class's
  > own two calls, on ADR 0022's clause that each geometry key arrives with the window
  > that writes it. The prediction was right, it was written 86 tickets early, and the
  > ticket that fulfilled it found this sentence waiting.
* **The `Recorder` bracket in `close()`** (`:166-175`) — `Roi.setStrokeWidth` recorded when
  the width really changed, in two flavours by `Recorder.scriptMode()`.
  `ij1/generic_dialog.py` rules the whole `Recorder` family out.
* **`setup()`** (`:82`, `:103-104`) — an empty method in ij1 itself.
* **`update()`** (`:211-220`), the static that lets *other* code push a width into this
  window's widgets. Its callers in ij1 are `ij.gui.Toolbar` and `ij.plugin.Selection`; PyFiji
  has neither caller, so building it would be a method with no way to be reached.
* **`addKeyListener(IJ.getInstance())`** (`:83`) — the main window's key handling, which is
  `ui/main_window`'s and not a per-frame registration in this port.
* **`isSplineFit`'s and `itemStateChanged`'s spline arms.** See those two functions: the
  guard they share is `roi instanceof PolygonRoi`, and PyFiji has no `ij.gui.PolygonRoi`, so
  every selection this tree can make takes the same arm and the *Spline fit* checkbox is a
  live widget over a dead branch. `ij1/straightener.py`'s `SPLINE_ABSENT` names the class from
  the other side.
"""
from __future__ import annotations

from pyfiji.ij1 import line, roi as roi_module, window_manager
from pyfiji.ij1.window_manager import WindowManager

#: `:17`, `public static final String LOC_KEY = "line.loc"`. The key `close:158` would write
#: and which the team's `IJ_Prefs.txt` does not carry — see the module docstring, where the
#: absence is the evidence rather than a gap.
LOC_KEY = "line.loc"

#: `:30`'s `super("Line Width")`. **Not `Line Width... `**: the row's label carries an
#: ellipsis and a trailing space and the window's title carries neither, which is why
#: `command-effects.tsv:162` reads `wins=Results|Line Width`.
WINDOW_TITLE = "Line Width"

#: `:18`, `sliderRange` — the `Scrollbar`'s maximum, so the widget offers 1..300 pixels.
#: **The text field is not bounded by it**: `textValueChanged` (`:92-102`) parses any number
#: and hands it to `line.set_width`, whose own clamp is 500 or the front image's larger
#: dimension (`Line.java:613-626`). So the two input paths of one window disagree about the
#: maximum by at least 200, and that is ij1's.
SLIDER_RANGE = 300

#: `:22`, `static LineWidthAdjuster instance` — **held opaquely, never called into**, exactly
#: as `command_finder.frame` is. What it is for is the test at `:31`: whether a window is
#: already up, and therefore whether a click raises one or builds one.
#:
#: A module global rather than a class attribute because that is what ij1's `static` is, and
#: because `Executer` builds a fresh object per click, so a class attribute would be shadowed
#: by whichever instance wrote it last.
#:
#: **Cleared by `ui/line_width_adjuster`'s `close`**, which is `:156`'s `instance = null`.
#: Without that clearing a click after the user shut the window would take the `to_front` arm
#: on a hidden widget and do nothing at all — the silent row ADR 0018 §3 refuses to have, and
#: the same failure `ui/command_finder.hideEvent` was given `frame = None` to avoid (#321).
instance = None

#: What `ui/` installs so that this class can open its window — the same seam as
#: `command_finder.show_listener`, `image_plus.show_listener` and `IJ.status_listener`, and
#: installed by `ui/main_window.MainWindow.__init__`.
#:
#: Called with no arguments and **returns the window**, which is then `instance` above. No
#: argument because `IJ_Props.txt:128` is a bare class name: there is no initial state a click
#: can carry, where `CommandFinder`'s listener takes the search string ij1 puts in its prompt.
show_listener = None


def is_polygon_roi(roi):
    """`roi instanceof PolygonRoi`, which two of this class's methods ask and **which is false
    for every selection this port can make.**

    `ij.gui.PolygonRoi` is the one absence the *Spline fit* checkbox sits on, and it is one
    absence rather than two: `isSplineFit` (`:149`) and `itemStateChanged` (`:192`) both ask
    it, so a single function is what keeps the two answers from drifting apart. ADR 0007 §6
    makes a polygon a `Roi` whose vertices are `xs`/`ys` (`roi.py:485-486`) — there is no
    subclass for `instanceof` to match, and therefore no `isSplineFit()`, `fitSpline()` or
    `removeSplineFit()` to delegate to. `ij1/straightener.py`'s `SPLINE_ABSENT` names the same
    class from the row that would have to *construct* one.

    Written as a function returning `False` rather than folded into its two callers so that
    the day the class exists there is one line to change and a test can pin the arm today.
    It is the honest shape of the reading too: the *test* is transcribed and the *type* is
    missing, which is a narrower claim than "the method does nothing".
    """
    return False


def is_spline_fit():
    """`isSplineFit()`, LineWidthAdjuster.java:144-151 — what the *Spline fit* checkbox shows.

        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp==null) return false;
        Roi roi = imp.getRoi();
        if (roi==null) return false;
        if (!(roi instanceof PolygonRoi)) return false;
        return ((PolygonRoi)roi).isSplineFit();

    Four tests, and **the third decides every call in this port**. PyFiji has no
    `ij.gui.PolygonRoi`: ADR 0007 §6 makes a polygon a `Roi` whose vertices are `xs`/`ys`
    (`roi.py:485-486`), so there is no subclass for `instanceof` to match and no
    `isSplineFit()` to delegate to. `ij1/straightener.py`'s `SPLINE_ABSENT` names the class as
    the absence it is, from the row that needs to *construct* one.

    So this returns `False` on every input, and it does so through the arm ij1 would take for
    a selection that is not a polygon — not through a refusal, because there is nothing here
    to refuse: a window that could not answer *is this spline-fitted?* would have no checkbox,
    and the checkbox is one of the three widgets the row's cell is about. The first two tests
    are transcribed anyway, because they are the two that a built `PolygonRoi` would still
    have to pass and a reader needs the shape to be right when it arrives.
    """
    imp = WindowManager.current_image                             # :145
    if imp is None:                                              # :146
        return False
    roi = imp.roi                                                 # :147
    if roi is None:                                              # :148
        return False
    if not is_polygon_roi(roi):                                  # :149
        return False
    # `:150` — `return ((PolygonRoi)roi).isSplineFit();`. Below a test nothing passes.
    return False


def update_roi():
    """`updateRoi()`, LineWidthAdjuster.java:121-142 — the slider's whole effect on the image.

    Two halves with the same body. The first acts on the front image's line selection; the
    second is a fallback that reaches **a selection that is no longer on any image**, through
    `Roi.getPreviousRoi()` and the image ID that clone kept.

    `roi.update_wide_line` is the statement both halves make, and its one named absence — the
    alpha-77 stroke colour — is written up there rather than here.

    **THE SECOND HALF IS UNREACHABLE IN THIS PORT AND THAT IS A PROPERTY OF `Roi`, NOT OF THIS
    ROW.** `:133`'s `previousRoi.getImageID()` reads `Roi.java:326-329`, which answers from the
    ROI's own `ImagePlus` when it has one and from a private `imageID` otherwise — and
    `imageID` is written in exactly one place, `Roi.clone()` (`Roi.java:849`,
    `r.imageID = getImageID()`). ADR 0007 §6 gives PyFiji's `Roi` no reference to an
    `ImagePlus` at all, which `roi.set_previous_roi` already records from the other side
    (*"`setImage(null)` has no counterpart here"*), so there is no field for the clone to
    carry and nothing an ID could be looked up by. `:134`'s `if (id>=0) return;` is therefore
    where every call ends, which is the same arm ij1 takes for a previous selection that was
    never attached to an image.

    It is named and not built because building it means giving `Roi` an image identity, which
    is an ADR and not a row.
    """
    imp = WindowManager.current_image                             # :122
    if imp is not None:                                           # :123
        roi = imp.roi                                             # :124
        if roi is not None and roi.is_line():                     # :125
            roi.update_wide_line(line.get_width())                # :126
            imp.draw()                                            # :127
            return                                                # :128
    previous_roi = roi_module.get_previous_roi()                  # :131
    if previous_roi is None:                                      # :132
        return
    # `:133-141` — `previousRoi.getImageID()` and the `WindowManager.getImage(id)` lookup it
    # feeds. See the docstring: no `Roi` here carries an image identity, so `:134`'s
    # `if (id>=0) return;` is where this method ends on every input.


def apply_width(value):
    """The two statements `run()`'s worker loop makes once it has woken,
    LineWidthAdjuster.java:116-117.

        Line.setWidth(value);
        updateRoi();

    A function rather than a method because the loop that calls it is in `ui/`, and because
    these two lines are the only part of `Runnable.run` that is not widget bookkeeping:
    `:114-115`'s `tf.setText` is the text field echoing the slider, and `:108-113` is the
    `wait()`. Splitting them that way is what lets the thread live beside the widgets it wakes
    for while the statements that change the model stay here.
    """
    line.set_width(value)                                         # :116
    update_roi()                                                  # :117


def parse_text_width(text):
    """`textValueChanged(TextEvent)`, LineWidthAdjuster.java:92-102 — the text field's arm,
    reduced to the number it decides on.

        int width = (int)Tools.parseDouble(tf.getText(), -1);
        if (width==-1) return;
        if (width<0) width=1;
        if (width!=Line.getWidth()) { slider.setValue(width); value = width; notify(); }

    Returns the width to adopt, or `None` for *do nothing* — which is both of ij1's two
    returns, and they are not the same return: `-1` from `parseDouble` means **the field does
    not hold a number**, and a width equal to the current one means it holds one that changes
    nothing. Collapsing them is safe only because the caller does the same thing in both
    cases, and the caller is `ui/line_width_adjuster`.

    **`-1` is a sentinel and a legal width at the same time, and ij1 gets away with it by
    ordering.** `parseDouble`'s default is `-1`, so a field reading exactly `-1` is
    indistinguishable from a field reading `abc` — both return at `:95`. A field reading `-2`
    is a number, survives `:95`, and is clamped to 1 by `:96`. So typing `-1` does nothing and
    typing `-2` sets the width to one, which is ij1's and is asserted rather than tidied.

    `ij.util.Tools.parseDouble` (`Tools.java:186-193`) is a `Double.parseDouble` in a
    `try`/`catch` returning the default; Python's `float()` in the same shape is the same
    function, and the `(int)` cast at `:93` truncates toward zero as Java does — which is why
    `int(float(...))` and not `round`.

    **The two-argument overload and not the one-argument one** (`:203-205`, whose default is
    `Double.NaN`): the `-1` this row's sentinel test compares against is the caller's own
    argument, so the sentinel is `:93`'s and not the parser's. `s==null` (`:187-188`) is the
    third return and has no counterpart — a `QLineEdit` has no null text.
    """
    try:
        width = int(float(text))                                  # :93
    except ValueError:
        width = -1                                                # Tools.parseDouble's default
    if width == -1:                                               # :95
        return None
    if width < 0:                                                 # :96
        width = 1
    if width != line.get_width():                                 # :97
        return width                                              # :98-100
    return None


def item_state_changed(selected):
    """`itemStateChanged(ItemEvent)`, LineWidthAdjuster.java:184-209 — the *Spline fit*
    checkbox, and **the state it must be left showing**.

        boolean selected = e.getStateChange()==ItemEvent.SELECTED;
        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp==null) {checkbox.setState(false); return;}
        Roi roi = imp.getRoi();
        int type = roi!=null ? roi.getType() : -1;
        if (roi==null || !(roi instanceof PolygonRoi) || type==Roi.FREEROI
                || type==Roi.FREELINE || type==Roi.ANGLE) {
            checkbox.setState(false);
            return;
        }
        ... poly.fitSpline() / poly.removeSplineFit() ...

    Returns the state the checkbox must show. ij1 calls `checkbox.setState` from inside this
    method; the widget is in `ui/` here, so the decision comes back as a value — the same
    arrangement `ij1/generic_dialog.py` uses for every field it does not own.

    **Every arm of the guard that this port can reach sets it false**, and the reason is
    `is_spline_fit`'s: there is no `ij.gui.PolygonRoi`, so `:192`'s second term is true for
    every selection and the method returns at `:193` whatever the user clicked. The checkbox
    is therefore a live widget that cannot be ticked — which is exactly what ij1 does to a
    user with a rectangle selected, so the *behaviour* is one of ij1's and the *reason* is
    this port's. Both are worth saying, because they come apart the day a `PolygonRoi` exists.

    `selected` is read and then decides nothing, which is ij1's shape too: `:185` computes it
    before the guard and `:198` is the first line that reads it. Kept as the parameter it is,
    so that the day `:198-208` becomes reachable the signature does not move.
    """
    imp = WindowManager.current_image                             # :186
    if imp is None:                                               # :187-188
        return False
    roi = imp.roi                                                 # :189
    roi_type = roi.type if roi is not None else -1                # :190
    if (roi is None                                               # :192
            or not is_polygon_roi(roi)
            or roi_type in (roi_module.FREEROI, roi_module.FREELINE, roi_module.ANGLE)):
        return False                                              # :193-194
    # `:196-208` — `fitSpline` / `removeSplineFit`, `Prefs.splineFitLines` and
    # `roi.notifyListeners`, none of which has a `PolygonRoi` to act on. See the docstring.
    return selected


def closed():
    """The statics half of `close()`, LineWidthAdjuster.java:154-177.

        super.close();
        instance = null;
        done = true;
        Prefs.saveLocation(LOC_KEY, getLocation());
        ... the Recorder bracket ...
        synchronized(this) {notify();}

    `super.close()` is `ui/plug_in_frame.PlugInFrame.close` — hide plus
    `WindowManager.removeWindow` — and `done`/`notify` are the worker thread's, so both stay
    on the widget's side. What is here is the one statement that outlives the window:
    `instance = null` (`:156`), which is what makes the row work a second time.

    `Prefs.saveLocation` (`:158`) and the `Recorder` bracket (`:166-175`) are the module
    docstring's two named absences.
    """
    global instance

    instance = None                                               # :156


class LineWidthAdjuster:
    """LineWidthAdjuster, LineWidthAdjuster.java:14-222. A `PlugInFrame`, one row, and the
    only class in `Image ▸ Adjust` whose click leaves a window behind.
    """

    def run(self, arg):
        """The constructor, LineWidthAdjuster.java:29-84, entered as `Executer` enters it.

        A `run` method rather than an `__init__`, `memory_monitor.MemoryMonitor.run`'s
        reason: the door `executer` opens, and a refusal inside an object's initialisation
        is one a caller cannot catch as a row's answer. It kept that shape when the row
        stopped refusing, because the reason is about where a *caller* stands and not about
        what the body does.

        `arg` is never read; `IJ_Props.txt:128` is a bare class name, so it is `""`.

        Three arms and the row takes two of them, which is `ij.plugin.CommandFinder.run`'s
        shape one submenu over: with a window up, raise it and return; otherwise build one.
        The third — ij1 constructing a `Frame` it then abandons — is the module docstring's
        divergence.
        """
        global instance

        # `:30` — `super("Line Width")` is `ui/plug_in_frame.PlugInFrame.__init__`, made by
        # the listener below rather than here; see the module docstring on the reordering.
        if instance is not None:                                  # :31
            window_manager.to_front(instance)                     # :32
            return                                                # :33
        if show_listener is None:
            raise RuntimeError(
                "LineWidthAdjuster.run has no way to open a window: "
                "line_width_adjuster.show_listener is unset. Install ui/main_window "
                "(the application does) or build a LineWidthAdjusterWindow directly "
                "(a test does).")
        # `:35-83` — `WindowManager.addWindow(this)`, the three widgets, `pack`, `show()` and
        # the worker thread, all of which the window does for itself. `:36`'s `instance = this`
        # is the assignment below: ij1 stores the frame it *is*, and this stores the frame the
        # listener made.
        instance = show_listener()                                # :35-83


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, **trailing space and all** — `IJ_Props.txt:128`'s
#: `adjust08`. See the module docstring: without the space this table would claim
#: `ij.plugin.Options("line")`'s row one submenu away, and `executer.MisdeclaredRows` is
#: what would say so.
#:
#: `MENU_ROWS` and not `MENU_GAPS` as of #406. **No `BUILT_LABELS`**, which
#: `executer.ROW_DECLARATIONS` requires only of a module whose `MENU_ROWS` holds more than
#: one label: this one holds one and a click runs it.
MENU_ROWS = {
    "Line Width... ": "",                             # IJ_Props.txt:128 adjust08
}

#: The class those labels run — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = LineWidthAdjuster
