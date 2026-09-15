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
built one of them, so this module has one caller; the rule is shared and the module is
where the next twenty will find it.

The image window is *not* one of them in the usual case:
`ImageWindow.java:143` calls `GUI.center(this)` only under the static
`centerOnScreen` flag a plugin sets, and the ordinary path is
`setLocationAndSize` — a different rule, with a cascade and a `Prefs` key, which
`ui/image_window.py` does not have either.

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
else-arm is the dialog PyFiji already builds. See its own docstring.

NOT TRANSCRIBED, and each for its own reason: `scale`/`scalePopupMenu` (a
`Prefs.getGuiScale()` of 1 on this install makes every one of them an early
return), `fixScrollbar` (Windows-8 workaround), `newNonBlockingDialog(String)` —
the one-argument overload, whose test is `GraphicsEnvironment.isHeadless()`,
`showCompositeAdvisory` (needs composite images), `createBlankImage` (marked
*Obsolete* in ij1 itself) and the `getScreenBounds` family (the composite above).

**The reason beside the one-argument overload used to read *"whose five callers
are all tool-options dialogs PyFiji has no tools for"*, and it was wrong in both
halves** ([#340](https://github.com/aseeber/PyFiji/issues/340)). `grep -rn
"newNonBlockingDialog(" ij/` finds **seven** callers outside this class, plus one
obsolete forwarder in `NonBlockingGenericDialog.java:91`. Five of the seven are
tool options — `ArrowToolOptions:27`, `PointToolOptions:65`, `RectToolOptions:42`,
`BrushTool:257`, `OverlayBrushTool:203` — the sixth is `Text.java:49`'s `Fonts`
dialog, and the seventh is `BatchProcessor.java:124`, a **menu row**:
`Process ▸ Batch ▸ Macro... ` and `Process ▸ Batch ▸ Virtual Stack...` both stop
there, and they are why `ij.gui.NonBlockingGenericDialog` is now a declared
mechanism. A stated reason that has gone false is worse than no reason, which is
`ij.get_directory`'s ruling on the `"plugins"` and `"macros"` arms; the difference
is that there the fix was to build the arm and here it is to say what the arm is.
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

    Returns the dialog. **The non-blocking arm raises**, because a session that turns the
    preference on has to be told that the row moved rather than get the wrong dialog
    quietly — see `docs/wayfinder/non-blocking-dialogs.md`.
    """
    from pyfiji.ij1 import generic_dialog, prefs
    from pyfiji.ij1.shortfall import NotTranscribed

    if (prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT)                    # :287
            and imp is not None
            and imp.win is not None):
        raise NotTranscribed(                                        # :288-290
            "Prefs.nonBlockingFilterDialogs is set, so GUI.newNonBlockingDialog returns "
            "an ij.gui.NonBlockingGenericDialog (GUI.java:288-290) — a non-modal dialog "
            "that substitutes a wait()/notify() monitor for AWT modality, registers "
            "itself in the Window menu, and closes with the image. PyFiji builds the "
            "else-arm's plain GenericDialog, which is what this install's "
            "prefs.options2=2 selects; clear Edit > Options > Misc > "
            "'Non-blocking filter dialogs' to take it")
    return generic_dialog.GenericDialog(title)                       # :292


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
