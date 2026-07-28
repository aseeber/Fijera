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

NOT TRANSCRIBED, and each for its own reason: `scale`/`scalePopupMenu` (a
`Prefs.getGuiScale()` of 1 on this install makes every one of them an early
return), `fixScrollbar` (Windows-8 workaround), `newNonBlockingDialog` (nothing
builds a `NonBlockingGenericDialog` yet), `showCompositeAdvisory` (needs composite
images), `createBlankImage` (marked *Obsolete* in ij1 itself) and the
`getScreenBounds` family (the composite above).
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
