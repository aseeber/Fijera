"""TRANSCRIPTION — ij/gui/GUI.java, the static utility that places a window.

`GUI` is ij1's grab-bag of GUI statics. One of them decides where nearly every
secondary window in ImageJ appears, and it is the only one transcribed here:

    public static void center(Window win, Component target) {       // :24-34
        if (win == null)
            return;
        Rectangle bounds = getMaxWindowBounds(target);
        Dimension window = win.getSize();
        if (window.width == 0)
            return;
        int left = bounds.x + Math.max(0, (bounds.width - window.width) / 2);
        int top = bounds.y + Math.max(0, (bounds.height - window.height) / 4);
        win.setLocation(left, top);
    }

**The vertical divisor is 4, not 2.** So "centred" is true of one axis only: a
dialog sits a quarter of the way down the free height, which is why Fiji's
ZProjection dialog lands at y=301 on a 1392-tall work area where the centre would
be 626. `docs/wayfinder/dialog-position.md` has the measurement — 40 sizes through
this exact method plus five real dialogs as shown, all agreeing — and the reason it
was worth measuring a rule this short: a top bias, a `/3` and a `/4` all reproduce
the one specimen [#36](https://github.com/aseeber/PyFiji/issues/36) had.

WHO CALLS IT
============
`GUI.center`/`centerOnImageJScreen` has **21 call sites in 21 files** outside
`GUI.java` itself, and `GenericDialog.java:1566` is one of them — the rest are
`MessageDialog`, `YesNoCancelDialog`, `HTMLDialog`, `SaveChangesDialog`,
`WaitForUserDialog`, `TextWindow`, `ControlPanel` and eleven `PlugInFrame`s. PyFiji has
built **two** of them as of [#620](https://github.com/aseeber/PyFiji/issues/620) —
`GenericDialog` and `YesNoCancelDialog` — so this module has two callers; the rule is
shared and the module is where the next nineteen will find it.

**The second caller is what made the sharing real rather than predicted.** For 578 tickets
this was one function with one caller, which is indistinguishable from a function inlined
into `ui/generic_dialog.place`; the second site is `ui/generic_dialog.center_on_imagej_screen`,
factored out on that commit, and it carries the `create()`-before-`frameGeometry()` trap
that `place`'s own docstring warns about. A rule with one user is a rule nobody has had to
state twice.

The image window is *not* one of them in the usual case:
`ImageWindow.java:143` calls `GUI.center(this)` only under the static
`centerOnScreen` flag a plugin sets, and the ordinary path is
`setLocationAndSize` — a different rule, with a cascade and a `Prefs` key, which
`ui/image_window.py` does not have either.

**And as of [#589](https://github.com/aseeber/PyFiji/issues/589) one menu row takes
the unusual case**, so this function has an image-window caller for the first
time: `Help ▸ About ImageJ...` calls `ImageWindow.centerNextImage()`
(`AboutBox.java:65`), and `image_window.take_center_on_screen` is the read.
What that row shows, and what this module's own framing would not have
predicted, is that the flag is not only about *where*: `ImageWindow.java:49`
reads the same static to zero the window's `textGap`, so a centred image window
is 11 px shorter than an uncentred one. `center` is handed the already-shortened
frame, which is why nothing here changes — `window_size` was always *"the frame
size, borders and title bar included"*, and the caller is what knows the band is
gone.

THE TWO ARGUMENTS, AND WHERE EACH COMES FROM
============================================
`window_size` is the **frame** size, borders and title bar included, because
`showDialog` calls this after `pack()` and `pack()` sizes the frame. That matters
more here than it does in ij1: AWT's dialog frame on this desktop is 41 px of title
bar and 18 px on each other edge, and Qt's is 31 and 0 — so the *same* rule fed each
toolkit's own frame lands the client in the same place horizontally and 3 px apart
vertically. `ui/generic_dialog.py` states that residual and a test pins it. Feeding
this function AWT's frame size instead would land PyFiji's client exactly on Fiji's,
at the cost of a correction term appearing in no line of ij1.

`bounds` is `getMaxWindowBounds(target)` — the screen containing `target`, shrunk by
what the OS reserves (`GUI.java:60-122`). Its two halves are
`GraphicsConfiguration.getBounds()` and `Toolkit.getScreenInsets()`, and **Qt's
`QScreen.availableGeometry()` is measured to be the same rectangle**: `0,0
2560x1392` from both toolkits on this box, with a 48 px taskbar at the bottom. So
the composite is not re-derived here; the caller passes the rectangle its own
toolkit reports. Which screen is `target`'s is likewise the caller's: ij1 reads
`component.getGraphicsConfiguration()` and falls back to the default screen device
when `target` is null (`:84`), and `ui/generic_dialog.py` makes that branch.

`newNonBlockingDialog(String, ImagePlus)` is the second thing here, added by
[#145](https://github.com/aseeber/PyFiji/issues/145) — a three-term guard whose
else-arm is the dialog PyFiji already builds. `newNonBlockingDialog(String)` is the
third, added by [#536](https://github.com/aseeber/PyFiji/issues/536), and it is a
different method with a different guard rather than a default argument. See each
one's own docstring.

NOT TRANSCRIBED, and each for its own reason: `scale`/`scalePopupMenu` (a
`Prefs.getGuiScale()` of 1 on this install makes every one of them an early
return), `fixScrollbar` (Windows-8 workaround) and `createBlankImage` (marked
*Obsolete* in ij1 itself).

**The `getScreenBounds` family was on that list until
[#599](https://github.com/aseeber/PyFiji/issues/599)**, which needed the one
overload `ScreenGrabber.java:49` calls — `getScreenBounds(Component)`, the
*un*-shrunk rectangle — and built `screen_bounds` below beside
`max_window_bounds`. The family is six overloads and this package now holds the
reduction of exactly one of them, which is why the list above lost a line rather
than a clause: the two that take a `Point` and the two that shrink by insets are
still absent, and `ij1/image_info.py`'s entry for `:378` says what that costs the
one other caller in this tree.

> **Two of the four, as of [#657](https://github.com/aseeber/PyFiji/issues/657).**
> `get_screen_bounds(point)` is built below, because `Prefs.getLocation:657` asks
> which screen a saved window location is on and there is no other way to answer.
> It takes `getScreenBounds(Point)` and `shrinkByInsets` together — the second
> arrives with null insets from `:91-93` and returns its argument — so the sentence
> above is now one `Point` overload short and one insets-shrinker short rather than
> two of each. `getMaxWindowBounds(Point)` (`:104-106`) is the remaining `Point`
> door and has no caller in this tree at all.

**The reason beside the one-argument overload used to read *"whose five callers
are all tool-options dialogs PyFiji has no tools for"*, and it was wrong in both
halves** ([#340](https://github.com/aseeber/PyFiji/issues/340)). `grep -rn
"newNonBlockingDialog(" ij/` finds **seven** callers outside this class, plus one
obsolete forwarder in `NonBlockingGenericDialog.java:91`. Five of the seven are
tool options — `ArrowToolOptions:27`, `PointToolOptions:65`, `RectToolOptions:42`,
`BrushTool:257`, `OverlayBrushTool:203` — the sixth is `Text.java:49`'s `Fonts`
dialog, and the seventh is `BatchProcessor.java:124`, a **menu row**:
`Process ▸ Batch ▸ Macro... ` and `Process ▸ Batch ▸ Virtual Stack...` both stop
there, and they are why `ij.gui.NonBlockingGenericDialog` was a declared
mechanism. A stated reason that has gone false is worse than no reason, which is
`ij.get_directory`'s ruling on the `"plugins"` and `"macros"` arms; the difference
is that there the fix was to build the arm and here it is to say what the arm is.

**And "both stop there" was itself the next reason to go false**
([#536](https://github.com/aseeber/PyFiji/issues/536)). They stop at `:124` only
while this module has no one-argument overload; with one, each of the three
callers that is a menu row walks straight past the constructor and stops on a
different mechanism — `addPanels` at `BatchProcessor.java:125` for the two batch
rows, `addSlider` at `Text.java:55` for `Fonts...`. The mechanism retired without
freeing a single label it gated, which is the first entry of that kind in this
tree's ledger, and `non_blocking_generic_dialog`'s module docstring is the
statement-by-statement account.
"""


def center(window_size, bounds):
    """center, GUI.java:24-34. Returns `(left, top)`, or `None` for no move.

    `window_size` is `(w, h)` of the **frame**; `bounds` is `(x, y, w, h)` of the
    work area. Plain tuples rather than a Rectangle class because ij1's own
    `java.awt.Rectangle` carries nothing this needs and PyFiji has no equivalent.

    `None` is the transcription of a *return*, not an error: ij1 leaves the window
    where it was in two cases — a null window (`:25-26`, which cannot happen here)
    and a zero width (`:29-30`, which can, and is measured). A caller that reads
    `None` as "0,0" would move a window ij1 does not touch.

    **`//` is safe against Java's `/` here, and the clamp is why.** Java truncates
    toward zero and Python floors, so the two disagree only where the numerator is
    negative and not a multiple of the divisor — and there `max(0, ...)` returns 0
    from both. `dialogpos-center.tsv`'s `262x1393` row is that case measured:
    `(1392-1393)/4` is `0` in Java and `-1` in Python, and both clamp to 0.
    """
    w, h = window_size
    if w == 0:                                                       # :29-30
        return None
    bx, by, bw, bh = bounds
    left = bx + max(0, (bw - w) // 2)                                # :31
    # The `/4`. And note `by +` has **no specimen on this desktop**: both monitors
    # sit at y=0 and the taskbar is at the bottom, so `shrinkByInsets` never lifts
    # `bounds.y` off zero here. `bx +` does have one — the second monitor is at
    # x=2560 and moving the ImageJ frame onto it moves the dialog to 3709.
    top = by + max(0, (bh - h) // 4)                                 # :32
    return left, top


def new_non_blocking_dialog(title, imp):
    """`newNonBlockingDialog(String, ImagePlus)`, GUI.java:286-293 — a **three-term** guard.

        if (Prefs.nonBlockingFilterDialogs && imp!=null && imp.getWindow()!=null) {
            NonBlockingGenericDialog gd = new NonBlockingGenericDialog(title);
            gd.imp = imp;
            return gd;
        } else
            return new GenericDialog(title);

    Three conjuncts, and only the first is a preference: an `ImagePlus` with **no window**
    takes the else-arm however the bit is set, which is the term ij1's own javadoc states
    (*"if … and 'imp' is displayed"*) and the one a reading of the preference alone would
    miss. All three are transcribed because all three decide the arm, and #145's assertion
    is over the arm *and* the resulting object's class rather than over the bit.

    **The else-arm is the arm this desktop takes, and the arm PyFiji has.**
    `prefs.NON_BLOCKING_DIALOGS_BIT` is bit 12 of `options2`, ij1's own `defaultOptions`
    sets bit 1 alone (`Prefs.java:584`), and the team's file says `prefs.options2=2` —
    so a fresh install, the team's install and the field's declaration all read false, and
    `docs/wayfinder/prefs-reference.txt:46` records it read off the running Fiji.

    WHAT THE TWO ARMS DIFFER BY, AND WHY NONE OF IT REACHES A CELL
    ==============================================================
    Six differences, all of them **on the non-blocking arm** — so the else-arm is not an
    approximation of the subclass, it is the superclass ij1 itself hands back:

      1. `setModal(false)` (`NonBlockingGenericDialog.java:17`), replaced by an explicit
         `wait()`/`notify()` monitor (`:47`, `:59`, `:65`, `:71`). **Both arms block the
         calling thread until OK or Cancel**, which is what makes the swap safe at all: a
         filter's `showDialog` resumes at the same statement with the same fields read.
      2. `WindowManager.addWindow(this)` on the event queue (`:26-33`), so the dialog gets
         a Window-menu row. This arm never asks for one, which is what makes the difference
         unreachable — and it is worth being exact about *which* half PyFiji lacks, because
         [#326](https://github.com/aseeber/PyFiji/issues/326) built one of the two.
         `WindowManager.add_window` and `get_all_non_image_windows` exist since that ticket,
         because `Window ▸ Show All` walks the list; what is still absent is the
         `Menus.insertWindowMenuItem` half and, behind it, *a non-image top-level window* —
         the mechanism 84 rows wait on, which is a window class and never a `Vector`.
         (~~*"PyFiji has no non-image window registry at all"*~~ — true when #145 wrote it.)
      3. A `WindowListener` on the image window so closing the image cancels the dialog
         (`:34-45`), removed in `dispose` (`:77-81`).
      4. `windowActivated` → `toFront()` + `WindowManager.setWindow(this)` (`:96-100`).
      5. `IJ.protectStatusBar(false)` in the constructor (`:18`).
      6. `notifyListeners` calls `Recorder.resetCommandOptions()` **for this subclass
         only** (`GenericDialog.java:1855-1856`), so a preview's repeated
         `dialogItemChanged` does not append duplicate options to a recording.

    **Numbers 2, 3 and 5 are structurally unreachable from a filter**, which is stronger
    than "no cell records them": `imp` and `windowListener` are package-private fields of
    `ij.gui.NonBlockingGenericDialog` (`:12-13`) and all four caller classes are in
    `ij.plugin.filter`, so no filter can read either. `gd.imp = imp` at `:289` is written
    by this factory and read only by `NonBlockingGenericDialog` itself.

    Number 6 is the only one that could move a reference key — `log` is one of the 41 —
    and it moves it on the arm this returns *nothing* on: the reset is guarded by
    `this instanceof NonBlockingGenericDialog`, so the plain dialog never calls it. PyFiji
    has no `Recorder` either (98 rows wait on it).

    The seventh candidate is `showHelp`'s modal-versus-not `HTMLDialog`
    (`GenericDialog.java:1918-1923`), and it is **conditional on the URL**: only a helpURL
    starting with `<html>` reaches it. Of the four callers only `RankFilters` calls
    `addHelp` at all, with `IJ.URL2+"/docs/menus/process.html#outliers"`, so every one of
    the 27 rows takes the `MacroRunner`/`BrowserLauncher` else-branch that is identical on
    both arms.

    And the construction difference is one line, not two: `NonBlockingGenericDialog`'s
    constructor is `super(title, null)` (`:16`) and `GenericDialog(String)` is
    `this(title, null)` (`:96-98`), so both reach `Dialog(null, title, true)` and the
    subclass then clears the modality. `instance = this` (`:19`) is set by both arms
    during `showDialog` (`GenericDialog.java:1854`); the subclass merely claims it
    earlier, and nothing here calls `getInstance()` in between.

    Returns the dialog. **The non-blocking arm now stops one statement in**, at `:289`'s
    `gd.imp = imp` — [#536](https://github.com/aseeber/PyFiji/issues/536) built the class
    this arm constructs, so what is left of the refusal is the single field that arm
    writes and the window listener `showDialog` installs from it. The sentence is
    `non_blocking_generic_dialog.IMAGE_LISTENER_ABSENT`, declared beside the statement it
    names. ~~*"PyFiji builds the else-arm's plain GenericDialog"*~~ — true of the whole
    subclass until #536, and now true of one statement of it. See
    `docs/wayfinder/non-blocking-dialogs.md`.
    """
    from pyfiji.ij1 import non_blocking_generic_dialog as nbgd
    from pyfiji.ij1 import generic_dialog, prefs
    from pyfiji.ij1.shortfall import NotTranscribed

    if (prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT)                    # :287
            and imp is not None
            and imp.win is not None):
        gd = nbgd.NonBlockingGenericDialog(title)                    # :288
        raise NotTranscribed(                                        # :289
            f"PyFiji has no {nbgd.IMAGE_LISTENER_ABSENT}; the dialog GUI.java:288 builds "
            f"is here and {gd.title!r} is the title it was built with, so clearing "
            f"Edit > Options > Misc > 'Non-blocking filter dialogs' is what gets this "
            f"row back to the plain GenericDialog the arm below returns")
    return generic_dialog.GenericDialog(title)                       # :292


def new_non_blocking_dialog_without_image(title):
    """`newNonBlockingDialog(String)`, GUI.java:273-278 — **the other overload.**

        public static GenericDialog newNonBlockingDialog(String title) {
            if (GraphicsEnvironment.isHeadless())
                return new GenericDialog(title);
            else
                return new NonBlockingGenericDialog(title);
        }

    Named apart from `new_non_blocking_dialog` above because Python has no overloading and
    the pair are different methods with different *guards*, which is `calibration
    .get_c_value_int`'s rule: the two-argument one tests a preference and an image, and
    this one tests nothing a PyFiji session can turn off. `GraphicsEnvironment.isHeadless()`
    is false wherever ADR 0001's target runs — a desktop Fiji at `C:\\Utility\\Fiji.app` —
    so **this overload always returns the subclass** and the if-arm is the one that cannot
    be taken here, exactly inverting its sibling.

    That inversion is the whole reason `ij.gui.NonBlockingGenericDialog` was a declared
    mechanism: #145's two-argument reading found the else-arm was the arm this install
    takes, and the one-argument overload has no else to fall into. Seven callers outside
    `GUI.java` reach it (`gui.py`'s module docstring counts them); two are menu rows,
    `Process ▸ Batch ▸ Macro... ` and `Process ▸ Batch ▸ Virtual Stack...`, and a third,
    `Edit ▸ Options ▸ Fonts...`, reaches it through `ij.plugin.Text:49`.

    **None of the three gets as far as showing it**, which
    [#536](https://github.com/aseeber/PyFiji/issues/536) measured and
    `non_blocking_generic_dialog`'s module docstring records statement by statement: the
    two batch rows stop at `BatchProcessor.java:125`'s `addPanels` one statement later and
    `Fonts...` at `Text.java:55`'s `addSlider` six statements later. So what this overload
    buys those rows is the constructor, and what it buys a *session* is the whole class,
    through the preference-gated sibling above.

    No headless arm is written, because the test it would be guarded by has no answer
    here: PyFiji is a Qt application and `QGuiApplication` is the thing that would decide
    it. ADR 0001 pins the target to a desktop, and a branch on a condition this port
    cannot evaluate would be a guess with an `if` in front of it.
    """
    from pyfiji.ij1 import non_blocking_generic_dialog as nbgd

    return nbgd.NonBlockingGenericDialog(title)                      # :277


#: `GUI.getMaxWindowBounds(Component)`'s answer for **the main window's screen**, supplied
#: by whoever owns a toolkit. `ui/main_window` installs it; `None` until it does, which is
#: `image_plus.show_listener`'s arrangement and its reason — `ij1/` names no Qt, and a
#: default here would be a screen rectangle nobody measured.
max_window_bounds_listener = None


def max_window_bounds():
    """`GUI.getMaxWindowBounds(IJ.getInstance())`, GUI.java:60-122 — the work area.

    **No argument, where ij1 has one**, and the argument is the whole of what this
    reduction gives up. ij1's composite is per-*component*: it reads
    `component.getGraphicsConfiguration()` for the screen that component is on and falls
    back to the default device when the component is null (`:84`). Every call site
    `ij1/` reaches today passes `IJ.getInstance()` — the main window — so PyFiji's seam
    answers for that one component and the fallback branch is unreachable rather than
    unbuilt. A second screen makes the two disagree, and `ij1/gui.py`'s docstring already
    records that the second monitor on this desktop sits at x=2560.

    Everything else about the composite is the caller's, as the module docstring says:
    `GraphicsConfiguration.getBounds()` shrunk by `Toolkit.getScreenInsets()`, which
    `QScreen.availableGeometry()` was measured to report identically — `0,0 2560x1392`
    from both toolkits, with a 48 px taskbar at the bottom.

    Built for [#326](https://github.com/aseeber/PyFiji/issues/326), whose
    `Window ▸ Cascade` and `Window ▸ Tile` are the first rows to need the rectangle
    **before** they have a window to ask (`WindowOrganizer.java:31,133`). Every earlier
    reader had one: `ui/image_window` caches it at construction and
    `ui/generic_dialog` reads Qt directly.

    Returns `(x, y, w, h)`, the tuple `center` takes as `bounds`.
    """
    if max_window_bounds_listener is None:
        raise RuntimeError(
            "gui.max_window_bounds_listener is unset. Install ui/main_window "
            "or a test double before asking ij1/ for a screen rectangle")
    return max_window_bounds_listener()


#: Every screen's bounds, in the toolkit's own device order — **not a `GUI` method at all**,
#: and that is why it is a third seam rather than an argument to the second.
#:
#: `JavaProperties.listMonitors` (`:138-159`) walks
#: `GraphicsEnvironment.getScreenDevices()` and each device's
#: `GraphicsConfiguration.getBounds()`; `ij.gui.GUI` never enumerates. So the thing being
#: supplied is `java.awt.GraphicsEnvironment`'s and it lives here because the two rectangles
#: beside it do and because `ij1/` names no Qt — `max_window_bounds_listener`'s arrangement
#: and its reason, for a third reader.
#:
#: `ui/main_window` installs it from `QGuiApplication.screens()`; `None` until it does.
#: [#648](https://github.com/aseeber/PyFiji/issues/648).
screen_device_bounds_listener = None


def screen_device_bounds():
    """Every screen's `(x, y, w, h)`, in the toolkit's device order.

    **The enumeration ij1 does with two nested loops** — `getScreenDevices()` and then each
    device's `getConfigurations()` (`JavaProperties.java:143-153`). The inner loop is
    flattened away here and the flattening is a divergence worth naming: an AWT
    `GraphicsDevice` can carry several `GraphicsConfiguration`s (one per pixel format), and
    Qt's `QScreen` is one screen with one geometry. ij1's own de-duplication is what makes
    them agree in practice — `:149`'s `!bounds.equals(bounds2)` drops a configuration whose
    rectangle repeats the previous one, and configurations of one device all share a
    rectangle — so the sequence this seam supplies is the sequence `java_properties
    .list_monitors` would have been handed after that filter on every machine either
    program runs on. The filter is transcribed there anyway, because it is `listMonitors`'
    statement and because it also catches two *devices* that report the same rectangle,
    which the flattening does not.

    Raises `RuntimeError` when unset, which is `max_window_bounds`' arrangement: a default
    here would be a screen list nobody measured, and `ij1/` has no toolkit to ask.
    """
    if screen_device_bounds_listener is None:
        raise RuntimeError(
            "gui.screen_device_bounds_listener is unset. Install ui/main_window "
            "or a test double before asking ij1/ for the screen list")
    return screen_device_bounds_listener()


#: `GUI.getScreenBounds(Component)`'s answer for **the main window's screen**, supplied by
#: whoever owns a toolkit. `ui/main_window` installs it; `None` until it does, which is
#: `max_window_bounds_listener`'s arrangement above and its reason.
screen_bounds_listener = None


def screen_bounds():
    """`GUI.getScreenBounds(IJ.getInstance())`, GUI.java:80-88,94-96 — the whole screen.

    **The same composite as `max_window_bounds` with `accountForInsets` false**, which in
    ij1 is literally the same method: `getScreenBounds(Component)` is
    `getScreenBounds(component, false)` (`:94-96`) and `getMaxWindowBounds(Component)` is
    `getScreenBounds(component, true)` (`:106-108`), one body, one boolean, and
    `shrinkByInsets` returning its argument unchanged when the insets are null (`:116`).
    So the pair here is two seams where ij1 has one method, and the reason is that the
    *caller's* toolkit is what supplies each rectangle (`max_window_bounds`' docstring):
    Qt spells the two as `QScreen.geometry()` and `QScreen.availableGeometry()`, two calls
    rather than one call with a flag, so the flag has nowhere to live on this side.

    **The difference is a taskbar and it is the whole of what this row buys.** On ADR
    0001's desktop the two answer `0,0 2560x1440` and `0,0 2560x1392`; the 48 px between
    them is the Windows taskbar, and `command-effects.tsv:395` records the screenshot as
    `img.w=2560 img.h=1440` — so `Plugins ▸ Utilities ▸ Capture Screen` photographs the
    taskbar and a row built on the work area would have cropped it off.

    **No argument, where ij1 has one**, for `max_window_bounds`' reason exactly and with
    one more caller to say it about. Two call sites in this tree pass a component:
    `ScreenGrabber.java:49` passes `IJ.getInstance()`, which is what this seam answers
    for, and `ImageInfo.java:378` passes the *image* window, which it does not —
    `ij1/image_info.py`'s `ABSENT_ABOVE_THE_WINDOW` entry carries that residue, and it is
    a narrower absence since #599 than the whole family it used to name.

    Built for [#599](https://github.com/aseeber/PyFiji/issues/599).

    Returns `(x, y, w, h)`, the same tuple `max_window_bounds` returns and `center` takes.
    """
    if screen_bounds_listener is None:
        raise RuntimeError(
            "gui.screen_bounds_listener is unset. Install ui/main_window "
            "or a test double before asking ij1/ for a screen rectangle")
    return screen_bounds_listener()


def get_screen_bounds(point):
    """`GUI.getScreenBounds(Point)`, GUI.java:60-71,91-93 — **which screen is that on?**

        for (GraphicsConfiguration config : getScreenConfigs()) {
            Rectangle bounds = config.getBounds();
            if (bounds != null && bounds.contains(point)) {
                Insets insets = accountForInsets ? … : null;
                return shrinkByInsets(bounds, insets);
            }
        }
        return null;

    The **first** of the two `Point` overloads the module docstring names as absent, and
    it is here because `Prefs.getLocation` is the only caller in this tree that needs one:
    `:657` asks it whether a saved window location is still on a screen. The second —
    `getMaxWindowBounds(Point)` (`:104-106`), the insets-shrinking twin — stays absent,
    because `accountForInsets` arrives false from `getScreenBounds(Point)` (`:91-93`) and
    nothing in `ij1/` reaches the other door.

    So `shrinkByInsets` is **not** skipped, it is called with null insets, which
    `GUI.java:113-116` returns unchanged. That is the one statement of this method a
    reader would otherwise go looking for.

    **`null` means *no screen contains it*, not *no screen*.** Both of this method's
    callers (ij1's one and this port's one) treat the null as "offscreen", and that is
    only sound because the loop is over every device: `screen_device_bounds` is the seam
    that supplies them, in the toolkit's own order, and `ij1/` has no other way to know a
    second monitor exists.

    `point` is `(x, y)` and the answer is `(x, y, w, h)` or `None`, which are `center`'s
    two tuple shapes. `Rectangle.contains(Point)` is half-open on the far edges —
    `x <= px < x+w` — so a point exactly on the right or bottom edge of a screen belongs
    to the *next* one, which is the arithmetic below and not a simplification of it.

    Built for [#657](https://github.com/aseeber/PyFiji/issues/657).
    """
    px, py = point
    for bx, by, bw, bh in screen_device_bounds():                    # :62
        if bx <= px < bx + bw and by <= py < by + bh:                # :63-64
            return (bx, by, bw, bh)                                  # :66, null insets
    return None                                                      # :70


def show_composite_advisory(imp, title: str) -> bool:
    """`showCompositeAdvisory(ImagePlus, String)`, GUI.java:160-168."""
    from pyfiji.ij1 import composite_image, generic_dialog, image_plus
    from pyfiji.ij1.ij import IJ

    if imp is None:                                                  # :161
        return True
    mode = (imp.display_mode
            if (imp.composite and imp.n_channels >= 1
                and imp.image_type != image_plus.COLOR_RGB)
            else -1)                                                 # ImagePlus.java:3113-3118
    if (mode != composite_image.COMPOSITE
            or imp.n_channels == 1
            or IJ.macro_running()):                                  # :161-162
        return True
    msg = (f"Channel {imp.position[0]} of this color composite "
           f"image will be processed.")                              # :163
    gd = generic_dialog.GenericDialog(title)                         # :164
    gd.add_message(msg)                                              # :165
    gd.show_dialog()                                                 # :166
    return not gd.was_canceled                                       # :167
