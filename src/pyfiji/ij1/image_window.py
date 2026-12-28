"""TRANSCRIPTION — ij/gui/ImageWindow.java, the frame around one image.

**Four ij1 files, one module.** `ImageWindow`, `StackWindow`, `ImageLayout` and
`ScrollbarWithLabel` lay out a single strip of screen between them, and the
arithmetic that closes the frame height spans all four — `ScrollbarWithLabel`
decides a selector's height, `StackWindow` sums it, `ImageLayout` places it, and
`ImageWindow` holds the total. Splitting ten constants and six functions across
four modules would hide exactly the relationship they exist to express, so each
citation names its own file instead. The Qt halves *are* split, into
`ui/image_window.py` and `ui/stack_window.py`, because there the class distinction
is the thing being reproduced.

Two things here are easy to get wrong and both are load-bearing:

  * The info line above the image is NOT a widget. ImageWindow overrides
    getInsets() to add TEXT_GAP to insets.top, and paint() draws the text into
    that band. Building it as a label puts it in the layout and shifts the canvas.
    Trap #5.
  * The 1 px border around the canvas is drawn by the WINDOW, not the canvas,
    and only under conditions (ImageWindow.java:409).
"""

from pyfiji.ij1 import awt_listener
from pyfiji.ij1.image_canvas import lower_zoom

# ImageWindow.java:18-21
MIN_WIDTH = 128
MIN_HEIGHT = 32
HGAP = 5
VGAP = 5

# ImageWindow.java:40 — the info-line band.
TEXT_GAP = 11

#: `ImageWindow.centerOnScreen`, ImageWindow.java:46 — a **static**, set by a plugin that
#: wants the next image centred and cleared by the first window that honours it (`:145`).
#:
#: **It is not a placement flag, and that is the finding
#: [#589](https://github.com/aseeber/PyFiji/issues/589) landed.** The name says where the
#: window goes and ij1 reads it in two places: `:142-143`'s `GUI.center(this)`, which is
#: the placement, and `:49`/`:72`'s `textGap = centerOnScreen?0:TEXT_GAP`, which takes the
#: **info line away** — so a centred window is 11 px shorter than the same image's ordinary
#: one and has no band to paint a subtitle into.
#:
#: The module docstring used to record the zeroing as something *"PyFiji does not do"*, and
#: the sentence outlived its reason: `Help > About ImageJ...` is `centerNextImage`'s one
#: caller among ij1's menu rows, and `command-effects.tsv:425` records that row's window as
#: `967,229,626,475` where `frame_size(600, 426)` with the band is 626x**486**. Eleven
#: pixels of a committed cell are the whole evidence that the second reading exists, which
#: is why a port that treated this as a `setLocation` would have been wrong in a term it
#: was already asserting.
_CENTER_ON_SCREEN = False


def center_next_image():
    """`ImageWindow.centerNextImage`, ImageWindow.java:711-713 — `centerOnScreen = true`.

    One statement, one caller in the menu tree (`AboutBox.java:65`), and the reason it is a
    function rather than a bare assignment is that the flag is **consumed** rather than
    read: `take_center_on_screen` below is `:142-145`, and keeping the pair together is
    what stops a second window inheriting the first one's centring.
    """
    global _CENTER_ON_SCREEN
    _CENTER_ON_SCREEN = True                                   # :712


def take_center_on_screen():
    """`ImageWindow.java:142-145`'s read — answer the flag **and clear it**.

        else if (centerOnScreen)
            GUI.center(this);
        nextLocation = null;
        centerOnScreen = false;

    `:145` is unconditional, so the flag is spent by the first window built after it is
    set whether or not that window is the one the plugin meant. Transcribed as a
    read-and-clear for exactly that reason: a reader that only *read* it would centre every
    image opened after `About ImageJ...` for the rest of the session, which is a divergence
    no single cell could show, because every cell records one row.

    `_NEXT_LOCATION` (`ImageWindow.nextLocation`, `:46`) is ij1's other placement
    static (`set_next_location` / `take_next_location`), and takes precedence over
    `_CENTER_ON_SCREEN` when both are set (`:140-143`).
    """
    global _CENTER_ON_SCREEN
    was, _CENTER_ON_SCREEN = _CENTER_ON_SCREEN, False           # :145
    return was


#: `ImageWindow.java:46`'s `private static Point nextLocation` — overrides the window
#: cascade for the next window opened and is cleared by `take_next_location` once read
#: (`:140-144`).
_NEXT_LOCATION: tuple[int, int] | None = None


def set_next_location(x, y=None):
    """`ImageWindow.setNextLocation`, `ImageWindow.java:716-722`.

    Accepts `(x, y)` or a `(x, y)` tuple/point; stores it until `take_next_location`
    consumes it (or `clear_next_location` resets state between runs/tests).
    """
    global _NEXT_LOCATION
    if y is None and isinstance(x, (tuple, list)):
        _NEXT_LOCATION = (int(x[0]), int(x[1]))                 # :717
    elif y is None and x is None:
        _NEXT_LOCATION = None                                    # :721
    else:
        _NEXT_LOCATION = (int(x), int(y))                        # :721


def get_next_location():
    """Return the pending `_NEXT_LOCATION` tuple without consuming it."""
    return _NEXT_LOCATION


def take_next_location():
    """`ImageWindow.java:140-144`'s read — answer `nextLocation` **and clear it**."""
    global _NEXT_LOCATION
    loc, _NEXT_LOCATION = _NEXT_LOCATION, None                   # :140-144
    return loc


def clear_next_location():
    """Clear `_NEXT_LOCATION` (and `_CENTER_ON_SCREEN`) for test isolation."""
    global _NEXT_LOCATION, _CENTER_ON_SCREEN
    _NEXT_LOCATION = None
    _CENTER_ON_SCREEN = False


def window_location(win):
    """Return `(x, y)` from any `ImageWindow` or stub, or `None` if unavailable."""
    if win is None:
        return None
    if hasattr(win, "get_location") and callable(win.get_location):
        loc = win.get_location()
        if isinstance(loc, (tuple, list)) and len(loc) >= 2:
            return (int(loc[0]), int(loc[1]))
    if hasattr(win, "bounds"):
        b = win.bounds() if callable(win.bounds) else win.bounds
        if isinstance(b, (tuple, list)) and len(b) >= 2:
            return (int(b[0]), int(b[1]))
    if hasattr(win, "x") and hasattr(win, "y"):
        return (int(win.x), int(win.y))
    return None

# ImageWindow.java:79-82 — `if (IJ.isLinux()) setBackground(ImageJ.backgroundColor);
#                           else setBackground(Color.white);`
# ADR 0001 pins the Windows branch, so: white, not the grey Linux gets.
IMAGE_WINDOW_BG = (255, 255, 255)
IMAGE_WINDOW_FG = (0, 0, 0)

# `java.awt.Frame.NORMAL` — the extended state with neither the ICONIFIED nor the
# MAXIMIZED bit set, so it is 0 rather than a flag. `ij.plugin.WindowOrganizer` is the
# only caller here and it passes nothing else (`WindowOrganizer.java:111,142`).
NORMAL = 0

# `ImageWindow.LOC_KEY`, ImageWindow.java:22 — the preferences key `setLocationAndSize`
# reads at `:164` and `close()` writes back at `:458`. Declared here because both ends of
# that round trip are named absences in this port and a key with no reader and no writer is
# still the name of the thing that is absent; `save_location_reached` below is the predicate
# that says when ij1 would write it.
LOC_KEY = "image.loc"

#: `IJ.getInstance()!=null` as `ImageWindow.close` asks it at `:426` — the **save-prompt**
#: reading of `ij!=null`, which [#493](https://github.com/aseeber/PyFiji/issues/493) ruled
#: PyFiji answers in the negative. The ruling was argued from the absence of a
#: `YesNoCancelDialog` form to draw; that form is built as of
#: [#620](https://github.com/aseeber/PyFiji/issues/620) and **the ruling does not move**,
#: because what `ij!=null` asks at `:426` is whether there is an `ij.ImageJ` instance and
#: PyFiji has none whatever it can draw. A reason going stale under a ruling that survives
#: it is `ij.get_directory`'s case; the constant is the ruling and this is the reason. The
#: other reading of the same test — *is there an application to hang a window off* — is
#: `IJ.getTextPanel:731`'s and is answered by a `show_listener` being installed; that one is
#: true in a running PyFiji and this one is not, which is the whole of why the constant is
#: here rather than derived from whether a window exists.
#:
#: A named constant and not a literal at the two call sites, so the day an `ij.ImageJ`
#: object exists this is one edit and the refusal below fires instead of an image being
#: discarded silently.
HAS_APPLICATION = False


def prompts_before_closing(imp, has_application, batch_mode, macro_running):
    """ImageWindow.close's `changes` decision, ImageWindow.java:419-427 — **six ways to no.**

        boolean virtual = imp.getStackSize()>1 && imp.getStack().isVirtual();
        boolean changes = imp.changes;
        Roi roi = imp.getRoi();
        if (roi!=null && (roi instanceof PointRoi) && ((PointRoi)roi).promptBeforeDeleting())
            changes = true;
        if (ij==null || ij.quittingViaMacro() || IJ.getApplet()!=null
                || Interpreter.isBatchMode() || IJ.macroRunning() || virtual)
            changes = false;

    A free function rather than a method because **three classes implement this port's
    window protocol** — `ui/image_window.ImageWindow`, the class below, and
    `command_survey._Window` — and the decision is the same arithmetic in all three where
    only the disposal differs. That is the split the module docstring's *"the arithmetic
    that closes the frame height"* paragraph already makes for the geometry.

    **It answers `False` for every window this port can build**, and the reason is ij1's
    own first disjunct rather than anything missing here. `IJ.getInstance()` is null in
    PyFiji — `ij1/commands.py` gives that reading for `File ▸ Quit`, and
    [#493](https://github.com/aseeber/PyFiji/issues/493) ruled that `ij!=null` read as one
    conjunct of a **save prompt** is the reading PyFiji answers in the negative. So
    `has_application` is `False` at every call site in this tree, the `if` at `:426` fires
    whatever the four terms above it computed, and `:438-444` is **unreachable rather than
    unbuilt** — `ij1/analyzer.reset_counter`'s arrangement, one class over, on the same
    dialog. Both of the things it reaches are built as of
    [#620](https://github.com/aseeber/PyFiji/issues/620); what is not is the *cancel*, and
    `raise_save_prompt` below says so.

    The parameter is here anyway, and named, for `analyzer.reset_counter`'s reason: the
    disjunction is ij1's and a port that hard-coded the outcome would lose the statement
    that produces it. The two below it are live predicates PyFiji really can answer.

    **`ij.quittingViaMacro()` is not a fifth parameter, because it is not a fifth absence.**
    It is an instance method of the very object `has_application` reports missing, and Java
    reaches it only through the `||`'s short-circuit — so a port with no `ImageJ` has one
    absence here and not two, and inventing an `IJ.quitting_via_macro()` to pass `False`
    would be stubbing a call that has no receiver. `:452-453`'s `ij.quitting()` is the same
    method on the same missing object, one screen further down.

    **`:423-425`'s `PointRoi` arm is not a parameter and is not probed**, which is the one
    reduction here. It can only push `changes` *up*, `:426` unconditionally pushes it back
    down, and `ImagePlus.ok_to_delete_roi` — the other site in this port that asks a
    `PointRoi` the same question — *raises* rather than answering, because
    `promptBeforeDeleting` reads a marker count and two counters ADR 0007's `Roi` does not
    carry. Probing it here would refuse a close ij1 performs, on an arm whose answer cannot
    reach the result.

    `virtual` (`:419`) is the same shape from the other side: `ImageStack.isVirtual` has no
    counterpart under ADR 0007's plane source — `image_plus.VirtualPlanes` is the nearest
    thing and nothing asks it this question — and it too is a disjunct of a condition that
    is already true.
    """
    if not has_application:                               # `ij==null`, :426
        return False
    if batch_mode or macro_running:                       # :426
        return False
    # `IJ.getApplet()!=null` (`:426`) has no counterpart: `ij1/ij.py` has no applet and
    # `ij1/commands.py`'s `startup` arm is the only place in this tree that names one.
    return bool(imp.changes)                              # :422


def raise_save_prompt(imp, parent=None) -> bool:
    """ImageWindow.close's `if (changes)` block, ImageWindow.java:428-445.

    Prompts with `YesNoCancelDialog(this, "ImageJ", msg)` (`:438`) and saves
    via `FileSaver(imp).save()` (`:442-443`) when Yes is pressed. Returns `True`
    to proceed with closing, or `False` when cancelled (`:439-440`) or when
    `FileSaver.save()` returns `False` (`:443`).
    """
    from pyfiji.ij1.file_saver import FileSaver
    from pyfiji.ij1.yes_no_cancel_dialog import YesNoCancelDialog

    name = imp.title                                      # :430
    if len(name) > 22:                                    # :431
        msg = f'Save changes to\n"{name}"?'               # :432
    else:
        msg = f'Save changes to "{name}"?'                # :434
    if imp.locked:                                        # :435
        msg += (
            "\nWARNING: This image is locked.\n"
            "Probably, processing is unfinished (slow or still previewing)."
        )                                                 # :436
    if parent is not None and hasattr(parent, "to_front"):
        parent.to_front()                                 # :437
    d = YesNoCancelDialog(parent, "ImageJ", msg)          # :438
    if d.cancel_pressed:                                  # :439
        return False                                      # :440
    if d.yes_pressed:                                     # :441
        fs = FileSaver(imp)                               # :442
        if not fs.save():                                 # :443
            return False
    return True


def save_location_reached(bounds, screen_width, screen_height, macro_running):
    """ImageWindow.close's preference write, ImageWindow.java:455-460 — **the guard, not the
    write.**

        Rectangle bounds = getBounds();
        if (!IJ.isMacro()
        && bounds.y<screenHeight/3 && (bounds.y+bounds.height)<=screenHeight
        && (bounds.x+bounds.width)<=screenWidth) {
            Prefs.saveLocation(LOC_KEY, new Point(bounds.x,bounds.y));
            xbase = -1;
        }

    **PyFiji writes no preferences file**, so `Prefs.saveLocation` is a named absence the
    way `ui/text_window.py:480` names the same call one class over. What is transcribed is
    the *predicate*, and it is transcribed because it is the one thing about this write a
    test can check: `docs/agents/measuring.md` §1 is a whole paragraph on the round trip —
    `setLocationAndSize` reads `Prefs.getLocation("image.loc")` at `:164` and this writes it
    back, so the last window to close becomes the next one's origin, through the file.

    **And the predicate says the write never happens on a reference cell.**
    `tools/command_effects.js` drives every row through `IJ.run(command, options)`, which
    sets `macroRunning` (`IJ.java:324-327`), so `!IJ.isMacro()` is false for all 424 rows of
    `command-effects.tsv`. The arm PyFiji cannot take is an arm the table never took either
    — which is why `File ▸ Close` can land with the write absent rather than refused.

    `IJ.isMacro()` and not `IJ.macroRunning()`: `:455` reads the `||`-of-two
    (`IJ.java:440-442`), and `ij1/ij.py` keeps the two apart because their call sites do
    not overlap. The second disjunct is permanently false here, so the caller passes the
    one flag it has.
    """
    x, y, w, h = bounds
    return (not macro_running                             # :455
            and y < screen_height / 3                     # :456
            and y + h <= screen_height
            and x + w <= screen_width)                    # :457


def initial_mag(img_w, img_h, screen_w, screen_h, xbase=0, ybase=0):
    """ImageWindow.setLocationAndSize, the fitting loop at ImageWindow.java:224-228:

        while (xbase+width*mag>screenWidth || ybase+height*mag>=screenHeight) {
            double mag2 = ImageCanvas.getLowerZoomLevel(mag);
            if (mag2==mag) break;
            mag = mag2;
        }

    Read the comparisons: `>` on the width test but `>=` on the height. Not a
    typo in the transcription — it is what the source says, and it means an image
    exactly as tall as the available screen still steps down a rung. A 2048^2
    image on a 2560x1440 desktop therefore opens at 50%, and the title bar reads
    " (50%)".

    NOT transcribed, all three in the same method:
      - PlotWindow is excluded from the loop entirely and always opens at 100%
        (ImageWindow.java:223).
      - Prefs.open100Percent, if set, zooms back in afterwards
        (ImageWindow.java:238-242), undoing the whole calculation.
      - **`screenHeight` is reduced by `sliderHeight`** (ImageWindow.java:220), so
        a stack window's fit is supposed to reserve the band. It is 0 every time
        this runs: `StackWindow`'s constructor calls `super(imp, ic)` — which is
        what calls this — *before* `addScrollbars` sets it (StackWindow.java:28-29),
        so the field only ever bites on a later refit. Reproducing the subtraction
        would make PyFiji's first open differ from Fiji's. Measured: the real stack
        opens at 1/3 either way, so this is a rule with no case rather than a
        divergence with one.
    """
    mag = 1.0
    while xbase + img_w * mag > screen_w or ybase + img_h * mag >= screen_h:
        m2 = lower_zoom(mag)
        if m2 == mag:
            break
        mag = m2
    return mag


def image_size_string(w, h, stack_size, bytes_per_px):
    """ImageWindow.getImageSize, ImageWindow.java:381 — the size in the info line.

    The unit suffixes are asymmetric: bare `K`, but `MB` and `GB`. And there are
    two different MB branches with different precision, so 5 MB prints as "5.0MB"
    while 5000 MB prints as "5000MB".
    """
    size = w * h * stack_size * bytes_per_px / 1024.0
    if size < 1024:
        s, unit = f"{size:.0f}", "K"
    elif size < 10000:
        s, unit = f"{size / 1024:.1f}", "MB"
    elif size < 1048576:
        s, unit = f"{round(size / 1024):.0f}", "MB"
    else:
        s, unit = f"{size / 1048576:.1f}", "GB"
    return (s[:-2] if s.endswith(".0") else s) + unit


def subtitle(w, h, bit_depth, stack_size=1, slice_no=1, label=None,
             animating=False, *, hyperstack=False, channels=1, slices=1,
             frames=1, channel=1, z_slice=1, frame=1):
    """ImageWindow.createSubtitle (`:309-378`) and StackWindow.createSubtitle (`:259-288`).

    Two terms here were measured in #36 rather than guessed at, and one of them is
    an *absence*:

      * **`(label)` after the counter** (`:318-322`), from
        `ImageStack.getShortSliceLabel`. The milestone's own import has none — #35
        measured `FolderOpener`'s slice labels as empty — so the real stack reads
        `1/17; 4302x2862 pixels; …` while a control whose slices were named reads
        `1/17 (s1); …`. The reference carries both, which is the only way to tell a
        missing term from an unbuilt one.
      * **While animating, the subtitle is the counter and nothing else**
        (`:323-325`), and the branch is guarded on `this instanceof StackWindow`, so
        it is a stack window's behaviour rather than an image's. Reachable since
        `Start Animation [\\]` runs (`ij1/animator.py`).
      * **Hyperstack `c:/z:/t:` coordinates** (`StackWindow.java:259-288`), omitting
        `"ch:"`-prefixed labels and matching `stackwin-geometry.tsv`'s `hyper234`.

    Still not transcribed: calibrated units (`:344-357`), the inverting-LUT suffix
    (`:375-376`), and the *single-image* label branch (`:327-341`), which quotes its
    label and appends `...` when it truncates where the stack branch does neither.
    """
    parts = []
    if hyperstack and stack_size > 1:                      # StackWindow.java:259-288
        hs_parts = []
        if channels > 1:                                   # :263
            hs_parts.append(f"c:{channel}/{channels}")
        if slices > 1:                                     # :264
            hs_parts.append(f"z:{z_slice}/{slices}")
        if frames > 1:                                     # :265
            hs_parts.append(f"t:{frame}/{frames}")
        if animating:                                      # :267
            return " ".join(hs_parts)
        if label and not str(label).startswith("ch:"):     # :269-271
            hs_parts.append(f"({label})")
        if hs_parts:
            parts.append(" ".join(hs_parts) + "; ")
    elif stack_size > 1:
        parts.append(f"{slice_no}/{stack_size}")
        if label:                                          # :319-322
            parts.append(f" ({label})")
        if animating:                                      # :323-325
            return "".join(parts)
        parts.append("; ")
    parts.append(f"{w}x{h} pixels; ")
    parts.append({8: "8-bit", 16: "16-bit", 24: "RGB", 32: "32-bit"}[bit_depth])
    parts.append("; " + image_size_string(w, h, stack_size, bit_depth // 8))
    return "".join(parts)


# -- StackWindow's slider band -------------------------------------------------
# Every number here was measured against the running Fiji in #36 rather than read
# out of ij1, because **none of them is ij1's**: the height comes from a native
# Win32 `Scrollbar`'s idea of its own preferred size. See
# `docs/wayfinder/stack-window.md`, and `stackwin-geometry.tsv` for the rows.

#: `ScrollbarWithLabel.getPreferredSize().height` — `max(bar.height, icon.height)`
#: (`ScrollbarWithLabel.java:43-47`), which on this desktop is `max(17, 14)`. The 17
#: is the platform's; a machine whose scrollbar metric differs has a different band.
SELECTOR_HEIGHT = 17

#: `ScrollbarWithLabel.getMinimumSize()` — 80x15 (`:51-53`). **The 15 is dead
#: weight**: `getPreferredSize` clamps only the *width* against the minimum, and the
#: height is the `max` above, so the minimum never reaches it. The 80 is live, but
#: only for an image narrower than itself — see `selector_width`.
SELECTOR_MIN_WIDTH, SELECTOR_MIN_HEIGHT = 80, 15

#: `Icon.WIDTH`/`HEIGHT` — `(int)(12*SCALE)`, `(int)(14*SCALE)`
#: (`ScrollbarWithLabel.java:150-151`), read once into `private final` fields at
#: construction, so `Prefs.getGuiScale()` is captured and not re-read. ADR 0001 pins
#: the scale at 1.
ICON_WIDTH, ICON_HEIGHT = 12, 14

#: `new BorderLayout(2, 0)` (`ScrollbarWithLabel.java:24`) — the gap between the icon
#: at WEST and the bar at CENTER. Measured: the bar starts at x=14 in a selector
#: whose icon is 12 wide.
ICON_GAP = 2

#: The box the layout actually gives the icon is **12x17**, not 12x14:
#: `BorderLayout.WEST` stretches the Canvas to the panel's height and the peer clears
#: the whole box to the component's background before `paint` runs, so three rows are
#: background rather than fill. Invisible on this desktop because both are white;
#: visible under `Prefs.blackCanvas`. `CONTEXT.md`'s nineteenth caution.
ICON_BOX_HEIGHT = SELECTOR_HEIGHT


def slider_height(selector_heights):
    """StackWindow.addScrollbars' accumulator, StackWindow.java:76,89,102.

        sliderHeight += <selector>.getPreferredSize().height + ImageWindow.VGAP;

    **A sum, not a number.** One selector cannot tell a sum from an assignment,
    which is why #36's reference carries a three-selector hyperstack control: three
    terms, 66. A plain 17-slice stack has one, so 22.

    And it is not an independent quantity — Σ(vgap + height) over the non-canvas
    components is exactly what `ImageLayout.preferredLayoutSize` accumulates for
    `i>0` (`ImageLayout.java:36-37`), which is why the frame height closes with
    residual 0 in all three measured cases rather than approximately.
    """
    return sum(h + VGAP for h in selector_heights)


def selector_label(n_channels, n_slices, n_frames, stack_size=None,
                   composite=False, image_channels=None):
    """StackWindow.java:84-85 — which letter the z selector's icon carries.

        char label = nChannels>1||nFrames>1?'z':'t';
        if (stackSize==dim[2] && imp.isComposite()) label = 'c';

    **A plain z-stack gets `'t'`, not `'z'`** — both other dimensions are 1, so the
    ternary falls through — and `'t'` is the branch `Icon.paint` sends to
    `drawPlayPauseButton` (`ScrollbarWithLabel.java:177-178`). That is why the
    milestone's stack has a play-pause button and no letter at all: the letters exist
    only on a hyperstack. Measured as `'t'` in #36 rather than reasoned about, because
    a test that pinned `'z'` would be pinning a reading of the intent.

    **`nChannels` and `dim[2]` are two different numbers, and `:85` reads the second.**
    `nChannels` is the local `addScrollbars` computed — 1 whenever the hyperstack gate is
    shut (`:19`, `:62-66`) — while `dim[2]` is the image's own channel count, which the
    gate does not touch. #52 found them conflated here: `image_channels` is `dim[2]` and
    defaults to `n_channels`, which is right in every case the gate is *open* and wrong
    for exactly the shape `:85` exists to catch. `Fluorescent Cells` is that shape — three
    channels, three planes, gate shut — so it reached this with `nChannels == 1` and
    `dim[2] == 3` and would have got `'t'`.
    """
    if image_channels is None:
        image_channels = n_channels
    if stack_size is not None and stack_size == image_channels and composite:
        return "c"
    return "z" if n_channels > 1 or n_frames > 1 else "t"


def block_increment(n):
    """StackWindow.java:93-94 (and :106-107 for the t selector).

        int blockIncrement = nSlices/10;
        if (blockIncrement<1) blockIncrement = 1;

    So 17 slices gives **1**, the same as the unit increment — a stack has to reach
    20 before a page differs from a step. Measured: `block=1` on the real stack.
    The c selector does not get this treatment; its block increment is a literal 1
    (`:81`).
    """
    return max(n // 10, 1)


def scrollbar_axes(stack_size, n_channels, n_slices, n_frames,
                   open_as_hyperstack, composite):
    """StackWindow.addScrollbars, StackWindow.java:51-113 — which selectors a window gets.

    Returns one `(slot, label, n)` per selector in ij1's own c/z/t order — `cSelector`,
    `zSelector`, `tSelector` are three separate fields (`:13`), so the slot is which field
    it lands in and the label is the letter its icon carries. **They are not always the
    same letter**, which is the whole of `:85`: a channels-only composite's bar is
    `zSelector` drawn with a `c`. The band's height is `slider_height` over one
    `SELECTOR_HEIGHT` per entry, and #52 is the ticket that needed the count to be more
    than one — `Mitosis (5D stack)`'s frame is 44 px taller than a one-band frame because
    it has three.

    **THE GATE IS `openAsHyperStack`, NOT THE DIMENSIONS**, which is the part a reading
    drops::

        nSlices = stackSize;                                        // :55
        hyperStack = imp.getOpenAsHyperStack();                     // :56
        int[] dim = imp.getDimensions();
        int nDimensions = 2+(dim[2]>1?1:0)+(dim[3]>1?1:0)+(dim[4]>1?1:0);   // :59
        if (nDimensions<=3 && dim[2]!=nSlices) hyperStack = false;  // :60-61
        if (hyperStack) {                                           // :62-66
            nChannels = dim[2]; nSlices = dim[3]; nFrames = dim[4];
        }
        if (nSlices==stackSize) hyperStack = false;                 // :67
        if (nChannels*nSlices*nFrames!=stackSize) hyperStack = false;      // :68

    `nChannels` and `nFrames` are fields initialised to **1** (`:19`) and are assigned
    *only* inside the `if (hyperStack)` block, while `nSlices` starts at the whole stack
    size. So with the flag shut the answer is always exactly one selector spanning every
    plane, whatever `getDimensions()` says — an image with dimensions `(2, 25, 1)` opened
    without the flag gets one bar of 50, not two.

    Three of the four assignments to `hyperStack` turn it *off* and none turns it on, so
    the flag is a ceiling. **Only the first of the three can change the selector set**, and
    the other two are transcribed as the two lines they are rather than as behaviour:

    * `:60-61` runs *before* the block, so shutting the gate there really does collapse the
      answer to one bar. This is the live one.
    * `:67` shuts it for a stack that is all z — and `:60-61` has always caught that shape
      first, because `nDimensions` is 3 and `dim[2]` is 1 while `nSlices` is still the whole
      stack. Reachable only at `stackSize == 1`, where there are no selectors either way.
    * `:68` shuts it for a triple that does not multiply out, and by then `nChannels`,
      `nSlices` and `nFrames` have **already been assigned** from that triple — so the
      selectors are built from it regardless, and the line changes nothing here. It cannot
      fire on a real image anyway: `getDimensions()` calls `verifyDimensions()`, which
      repairs the triple before returning it (ADR 0007), and PyFiji's shape cannot
      contradict its data at all.

    What both dead lines *do* affect is the `hyperStack` field, which `ImagePlus.setStack`
    reads at `:866` to decide whether the window needs replacing. That is a later ticket's,
    and it is why they are here as citations.

    **`:85`'s letter override is the channels-only composite's**, and it is why
    `Fluorescent Cells` shows a `c` bar rather than a `t` one: with the gate shut its three
    channels are three `nSlices`, `:84`'s ternary picks `'t'`, and `stackSize==dim[2] &&
    imp.isComposite()` corrects it. See `selector_label`, which holds that rule.
    """
    hyper = open_as_hyperstack
    n_dimensions = 2 + (n_channels > 1) + (n_slices > 1) + (n_frames > 1)   # :59
    if n_dimensions <= 3 and n_channels != stack_size:                      # :60-61
        hyper = False
    if hyper:                                                              # :62-66
        c, z, t = n_channels, n_slices, n_frames
    else:
        c, z, t = 1, stack_size, 1                                         # :19, :55
    out = []
    if c > 1:                                                              # :73
        out.append(("c", "c", c))
    if z > 1:                                                              # :83
        out.append(("z", selector_label(c, z, t, stack_size, composite,    # :84-85
                                        image_channels=n_channels), z))
    if t > 1:                                                              # :99
        out.append(("t", "t", t))
    return tuple(out)


def selector_width(canvas_preferred_width):
    """ImageLayout.layoutContainer, ImageLayout.java:98-102.

        int scrollbarWidth = target.getComponent(0).getPreferredSize().width;
        Dimension minSize = m.getMinimumSize();
        if (scrollbarWidth<minSize.width) scrollbarWidth = minSize.width;

    **The selector's own preferred width is never used.** It is set to the canvas's,
    floored at its own minimum of 80 — so the 80 in `getPreferredSize` is a floor for
    a tiny image and nothing else. Measured both ways: 1434 for the real stack's
    1434-px canvas, and 80 for a 64-px one, where the selector ends up **wider than
    the image it belongs to**.
    """
    return max(canvas_preferred_width, SELECTOR_MIN_WIDTH)


def selector_origins(canvas_h, selector_heights):
    """The y of each selector, in the client coordinates PyFiji's window uses.

    `ImageLayout.moveComponents` walks its own accumulator
    (`ImageLayout.java:62-69`): the canvas at `insets.top + vgap`, then
    `y += vgap + d.height` before each following component. So **there is a VGAP
    between the canvas and the first selector**, which the scaffolding widget omitted
    — it put the bar flush against the canvas. Measured: canvas ends at frame y=1001
    and the selector starts at 1006.

    Not transcribed: the centring slack `moveComponents` adds first
    (`y += height/2`, `:61`). It is 0 in all three measured cases because
    `preferredLayoutSize` leaves the window no slack to centre in; a resized window
    would have some, and a resizable image window is not this map's.
    """
    y = TEXT_GAP + VGAP + canvas_h
    out = []
    for h in selector_heights:
        y += VGAP
        out.append(y)
        y += h
    return out


# The three colours `Icon.paint` uses (`ScrollbarWithLabel.java:173,188,194,202`).
# `Color.darkGray` is (64,64,64), and it is what tells the play branch from the pause
# branch: the idle triangle contains **no black at all**, so an icon drawn in black
# is right in shape and wrong in weight. Measured, not read.
ICON_FILL = (255, 255, 255)
ICON_IDLE_COLOR = (64, 64, 64)
ICON_INK_COLOR = (0, 0, 0)

#: `ImageJ.SansSerif14` and the baseline `drawLetter` draws at (`:184-189`).
ICON_LETTER_FONT_SIZE = 14
ICON_LETTER_ORIGIN = (2, 12)

#: The triangle (`:204-207`) and the two bars (`:196-200`). The `10` on the triangle
#: against the `8` on the bars is ij1's, not a slip: the play glyph reaches further
#: right than the pause glyph does.
ICON_IDLE_PATH = ((3, 2), (10, 7), (3, 12))
ICON_BAR_X = (3, 8)
ICON_BAR_Y = (3, 11)
ICON_BAR_STROKE = 2


def draw_slider_icon(painter, type_char, animating=False):
    """Icon.paint, ScrollbarWithLabel.java:172-215 — through a `Painter`.

    Toolkit-free for the reason `roi.draw_roi` is: the geometry is the thing being
    reproduced and it should be assertable without a window. The **residual** still
    needs pixels, and #36 committed them at both sizes.

    Fills only its own 12x14 (`:173-174`) and leaves the rest of the box to whatever
    cleared it — which is what makes the box 12x17 and the paint 12x14, and which is
    invisible here only because both are white. `CONTEXT.md`'s nineteenth caution.

    Antialiasing is on for the whole method (`:176`), and it is what produces the
    triangle's 22 fringe pixels around its 24 solid ones. The **bars** need
    `Painter`'s stroke normalisation as well: Java2D's default `STROKE_NORMALIZE`
    centres a stroke on pixel centres, so `drawLine(3,3,3,11)` at width 2 covers
    x 2.5 to 4.5 — half of column 2, all of 3, half of 4 — and the square cap
    stretches it from y 2.5 to 12.5. Drawn without that offset Qt gives two *solid*
    columns and one row less, which is 48 pixels wrong out of 168. Measured both ways.
    """
    painter.set_color(ICON_FILL)                          # :173
    painter.fill_rect(0, 0, ICON_WIDTH, ICON_HEIGHT)      # :174
    painter.set_antialias(True)                           # :176
    if type_char == "t":                                  # :177-178
        _draw_play_pause(painter, animating)
    else:
        _draw_letter(painter, type_char)


def _draw_letter(painter, type_char):
    """Icon.drawLetter, ScrollbarWithLabel.java:183-190.

    Hyperstack-only: a plain stack's selector is labelled `'t'` and gets the button.
    Here because #36 committed both letters' pixels, so it is evidenced rather than
    speculative — but nothing this map opens reaches it.
    """
    painter.set_font(ICON_LETTER_FONT_SIZE)               # :184-187
    painter.set_color(ICON_INK_COLOR)                     # :188
    painter.draw_string(type_char, *ICON_LETTER_ORIGIN)   # :189


def _draw_play_pause(painter, animating):
    """Icon.drawPlayPauseButton, ScrollbarWithLabel.java:192-215."""
    if animating:
        painter.set_color(ICON_INK_COLOR)                 # :194
        painter.set_stroke_width(ICON_BAR_STROKE)         # :195
        for x in ICON_BAR_X:                              # :199-200
            painter.draw_line(x, ICON_BAR_Y[0], x, ICON_BAR_Y[1])
        painter.set_stroke_width(1)                       # not ij1's; see below
        # ij1 never restores the stroke because the Graphics is per-paint and thrown
        # away. A `Painter` may be reused, so leaving a 2-wide stroke set would make
        # the next caller's lines wrong — a leak with no ij1 counterpart, and the
        # only line in this function that is not a transcription.
    else:
        painter.set_color(ICON_IDLE_COLOR)                # :202
        painter.fill_path(ICON_IDLE_PATH)                 # :203-213


def show_slice(imp, n):
    """StackWindow.showSlice and StackWindow.setSlice, StackWindow.java:218-223,320-326.

        public void showSlice(int index) {
            if (imp!=null && index>=1 && index<=imp.getStackSize()) {
                setSlice(imp,index);
                ...
        private void setSlice(ImagePlus imp, int n) {
            if (imp.isLocked()) { IJ.beep(); IJ.showStatus("Image is locked"); }
            else imp.setSlice(n);

    **The guard is not `ImagePlus.setSlice`'s** — it is `StackWindow`'s own, and it
    is why dragging the slider of an image a command has locked *complains* rather
    than silently doing nothing. ADR 0009 already greys the sliders for the duration
    of a lock; this is the second half of the same behaviour, for the window that has
    not repainted yet.

    Lives on this side rather than on the window because two callers need it and
    only one of them can see a widget: the slider handler in `ui/stack_window.py`,
    and `ij1/animator.py`'s loop, which reaches it exactly where ij1's reaches
    `swin.showSlice` (`Animator.java:208`). Returns True when the slice moved, which
    ij1 does not — nothing in ij1 asks, and the loop here does not either; it is for
    tests, which would otherwise have to infer a beep.

    **`:221`'s `SyncWindows.setZ(this, index)` is not transcribed, and the reason is the
    collapse rather than the absence.** `ij.plugin.frame.SyncWindows` is built as of
    [#547](https://github.com/aseeber/PyFiji/issues/547) and this is one of its three
    publishers in the 1.54p tree — but the broadcast belongs to `showSlice` (`:218-223`) and
    not to the private `setSlice` (`:320-326`), and this function is both. A selector drag
    reaches here through `ui/stack_window.StackWindow._selector_moved`, which is where ij1
    reaches `syncWindows(source)` with the **selector's** value; broadcasting the flat index
    from here as well would hand every synced window a second, different position on the same
    drag, and for a hyperstack the two numbers are not equal.

    So the publisher this function carries for ij1 — `ij1/animator.py`'s loop, which stands
    exactly where `Animator.java:208` stands — does **not** broadcast, and an animation on a
    ticked window moves that window alone. Declared rather than smoothed: prising the two
    halves apart is what would fix it, and that is a change to this function's callers rather
    than to this line.
    """
    from pyfiji.ij1.ij import IJ

    if imp is None or not 1 <= n <= imp.stack_size():      # :219
        return False
    if imp.locked:                                         # :321-323
        IJ.beep()
        IJ.show_status("Image is locked")
        return False
    imp.set_slice(n)                                       # :325
    return True


def window_height(canvas_h, band, text_gap=TEXT_GAP):
    """`ImageLayout.preferredLayoutSize`'s height, less the window decoration.

    Frame height is `insets + 2*VGAP + canvas + band`; PyFiji's window is frameless,
    so `insets.top` contributes only its `textGap` term and the sides contribute
    nothing. Verified against all three measured cases with residual 0.

    `frame_size` below is the same sum *with* the decoration, which is what #43's
    effect reference records — see there for why both exist.

    `text_gap` is a **parameter and not a read of the module's own static**, so that this
    stays a function of its arguments: `ImageWindow.java:49` resolves the static once, into
    an instance field, and every later use is of the field. A function that re-read the
    static would answer differently for the same window depending on what some other
    plugin had done since. `_CENTER_ON_SCREEN`'s comment is why it is ever 0.
    """
    return text_gap + 2 * VGAP + canvas_h + band


# -- Where a window lands, and how big its frame is ----------------------------
# #43's effect reference records `img.win` as `java.awt.Window.getBounds()` — the
# **frame**, decoration included, on the desktop it was measured on. PyFiji's own
# window is frameless (see `window_height`), so nothing here is what PyFiji shows: it
# is the arithmetic ij1 performs, reproduced so the reference's cell can be asserted
# against a derivation rather than against a copied string. #49 is the ticket that
# needed it, and `docs/wayfinder/command-effects.md` is where the split is written up.
#
# WHY IT IS IN `ij1/` WHEN ONLY A TOOL AND A TEST CALL IT
# ------------------------------------------------------
# Every caller today is `tools/command_survey.py` or a test, which is a fair thing to
# ask about. It lives here because **it is a transcription**: `setLocationAndSize`,
# `getInsets` and `preferredLayoutSize` are ij1 methods, and this repo's layout rule is
# one module per ij1 class, named after it (`ij1/__init__.py`'s map). Putting these
# hundred lines in `tools/` would put ij1 source-derived arithmetic outside
# `src/pyfiji/ij1` for the first time, and would put it somewhere the *next* command
# ticket has to import a tool to reach. Every invariant row from #50 onward needs
# `img.win`, so the second caller is already scheduled rather than hoped for.

#: ImageWindow.java:37-38 — `private static final int XINC = 12, YINC = 16`. The
#: cascade offset per window, and asymmetric: 12 across, 16 down.
XINC, YINC = 12, 16

#: `super.getInsets()` — the native Win32 frame decoration, **measured** and not ij1's.
#: `stackwin-geometry.tsv` records `window insets(false)` as `42,8,8,8` with
#: `textGap` 11, so the platform's own contribution is `(31, 8, 8, 8)` in ij1's
#: `(top, left, bottom, right)` order. A desktop whose title bar or border differs has
#: a different frame, exactly as `SELECTOR_HEIGHT`'s 17 is this platform's.
FRAME_INSETS = (31, 8, 8, 8)

def small_image_margins(img_w, img_h, mag=1.0):
    """ImageWindow.getInsets(true)'s two extra terms, ImageWindow.java:264-275.

        extraWidth = (int)((MIN_WIDTH - imp.getWidth()*mag)/2.0);
        if (extraWidth<0) extraWidth = 0;
        extraHeight = (int)((MIN_HEIGHT - imp.getHeight()*mag)/2.0);
        if (extraHeight<0) extraHeight = 0;

    **The padding an image too narrow for the window's minimum gets**, split evenly
    down the two sides — and `(int)` truncates, so an odd shortfall loses a pixel
    rather than rounding: a 121-px image is 7 short of `MIN_WIDTH` and gets 3 a side,
    not 3.5. That asymmetry is `Bat Cochlea Volume`'s whole `+32` frame width against
    the `+26` a wide image gets, and it is the only measured row that shows it — the
    stack-window reference's three cases are 64 px (margin 32, exactly half of 64) and
    1434 px (margin 0), both of which divide evenly.

    `extraHeight` **does have a case**, and not in the stack-window reference: the
    precondition's second window is the 16x16 `second`, and #43 recorded its frame as
    `154,92` on every row that closes the specimen. 16 is 16 short of `MIN_HEIGHT`, so
    that cell is `extra_h = 8` measured — the only evidence either margin's height half
    has, and the reason `frame_size` asserts against five cases rather than four.
    """
    extra_w = int((MIN_WIDTH - img_w * mag) / 2.0)            # :271
    extra_h = int((MIN_HEIGHT - img_h * mag) / 2.0)           # :273
    return max(extra_w, 0), max(extra_h, 0)                   # :272, :274


def frame_insets(img_w, img_h, mag=1.0, text_gap=TEXT_GAP):
    """ImageWindow.getInsets(true), ImageWindow.java:264-277.

        insets = new Insets(insets.top+textGap+extraHeight, insets.left+extraWidth,
                            insets.bottom+extraHeight, insets.right+extraWidth);

    `(top, left, bottom, right)`, ij1's order. **`textGap` is added to the top only**,
    which is the info-line band the module docstring warns is not a widget; the small-
    image margin is added to all four.

    `text_gap` is the window's resolved `textGap` field — 0 for one built under
    `center_next_image`. See `window_height` for why it is an argument.
    """
    top, left, bottom, right = FRAME_INSETS
    extra_w, extra_h = small_image_margins(img_w, img_h, mag)
    return (top + text_gap + extra_h, left + extra_w,          # :276
            bottom + extra_h, right + extra_w)


#: The **platform's** minimum frame width, measured off #43's `Image ▸ Zoom ▸ Set... `
#: cells and not ij1's arithmetic — `GetSystemMetrics(SM_CXMIN)`, which Win32 applies
#: through `WM_GETMINMAXINFO` to any `setSize` a `java.awt.Frame` asks for.
#:
#: **The evidence is two computed widths and one recorded one.** `Zoom.setZoom`'s
#: area-selection branch (`Zoom.java:217`) asks for
#: `srcWidth*mag + insets.right + insets.left + HGAP*2`, which is `32+40+40+10 = 122`
#: on #43's 64x64 specimen and `32+24+24+10 = 90` on its 96x64 one — the two differ
#: because `small_image_margins` differ. Both rows recorded `img.win` as
#: `1564,137,136,114`: the same width, from two different arithmetic answers, neither
#: of them 136. No reading of ij1 produces one number there, so the clamp is the
#: platform's. `zoom.Zoom.set_zoom` is where it is applied and
#: `tests/test_zoom.py` re-derives both 122 and 90 rather than quoting 136 twice.
#:
#: **And it is why that row is recorded `invariant`.** The tier is measured from
#: whether the observable moved across two specimens (ADR 0014); here the two answers
#: were specimen-dependent and the floor erased the difference before the reference
#: could see it. A machine whose `SM_CXMIN` differs would record `Set... ` as
#: specimen-dependent and change nothing about ij1 — the same standing as
#: `SELECTOR_HEIGHT`'s 17 and `FRAME_INSETS`' 42,8,8,8.
MIN_FRAME_WIDTH = 136


def frame_size(img_w, img_h, mag=1.0, selector_heights=(), text_gap=TEXT_GAP):
    """ImageLayout.preferredLayoutSize, ImageLayout.java:28-42 — what `pack()` gives.

        for (i=0; i<nmembers; i++) {
            Dimension d = m.getPreferredSize();
            if (i==0 || !ignoreNonImageWidths)              // :34
                dim.width = Math.max(dim.width, d.width);
            if (i>0) dim.height += vgap;
            dim.height += d.height;
        }
        dim.width  += insets.left + insets.right + hgap*2;
        dim.height += insets.top  + insets.bottom + vgap*2;

    **The width is a `max`, not the canvas's**, and that is the term a reading would
    drop: a 64-px image gets a 170-px frame because the selector's preferred width is
    80 — `ScrollbarWithLabel.getPreferredSize` returns its *minimum* width
    (`ScrollbarWithLabel.java:43-47`) and only `layoutContainer` stretches it to the
    canvas (`selector_width`). Measured both ways: 1460 for the 1434-px canvas where the
    canvas wins, 170 for the 64-px one where the selector does.

    **`:34`'s guard is `ignoreNonImageWidths`, and it is not the `if` below.** That flag
    is a real field with one setter (`ImageLayout.java:54`) and one caller,
    `PlotWindow.java:253` — so for an `ImageWindow` or a `StackWindow` it is False and
    the `max` runs over every component. The Python `if selector_heights:` is a
    different thing entirely: the loop degenerating when the canvas is the only
    component, where ij1's `max` over one term is the canvas. Naming both because
    conflating them is how a plot window would silently get a stack window's width.

    The height reuses `window_height`, which #36 already closed against three measured
    cases with residual 0; this adds the decoration `window_height` leaves out. Tying
    them together rather than writing the sum twice is deliberate — the two differ by
    exactly the frame, and a change to one that did not move the other would be a bug
    in whichever was not asserted.

    Verified against all five cases anything has measured: `stackwin-geometry.tsv`'s
    `real17` 1460x1036, `small17` 170x146 and `hyper234` 170x190, and two of #43's own
    cells — `Bat Cochlea Volume` at 153x236 and the precondition's 16x16 `second` at
    154x92, which is the only one that exercises either margin's *height* half.

    `selector_heights` empty is the plain `ImageWindow` case, and the `if` is ij1's
    `max` collapsing to the canvas when there is one component: `second` is 154 px wide
    for a 16-px image because of the margins, not because of a selector it has not got.
    """
    return packed_frame_size(img_w, img_h, mag, int(img_w * mag),
                             int(img_h * mag), selector_heights, text_gap)


def packed_frame_size(img_w, img_h, mag, canvas_w, canvas_h, selector_heights=(),
                      text_gap=TEXT_GAP):
    """`frame_size` for a canvas that is **not** showing the whole image.

    `ImageLayout.preferredLayoutSize` reads the canvas's own preferred size, which is
    `ImageCanvas.getPreferredSize()` — `(dstWidth, dstHeight)`, `ImageCanvas.java:590`
    — and `getInsets(true)`'s margins read `imp.getWidth()*mag`. Those two are the same
    number only while the whole image fits, which is every case `frame_size` above was
    verified against and **not** every case `Image ▸ Zoom` produces: `To Selection` on
    #43's 96x64 specimen ends at `mag=24` with the canvas 768x512, because `canEnlarge`
    stopped growing the window six rungs earlier. `96*24` is 2304, and a frame computed
    from it would be 2330 px wide where the reference recorded **794**.

    So the two arguments are separated here and `frame_size` is this with the assumption
    named. Nothing else changes: `frame_size`'s five verified cases all pass
    `canvas = int(img*mag)` and get the identical answer.
    """
    width = canvas_w
    if selector_heights:                                       # :33 — see above
        width = max(width, SELECTOR_MIN_WIDTH)
    top, left, bottom, right = frame_insets(img_w, img_h, mag, text_gap)
    return (width + left + right + 2 * HGAP,                   # :40
            window_height(canvas_h, slider_height(selector_heights), text_gap)
            + top - text_gap + bottom)                         # :41


def extra_size(insets, band=0):
    """ImageWindow.getExtraSize, ImageWindow.java:552-565 — the frame minus the canvas.

        Insets insets = getInsets();
        int extraWidth  = insets.left+insets.right + 10;
        int extraHeight = insets.top +insets.bottom + 10;
        if (extraHeight==20) extraHeight = 42;
        int members = getComponentCount();
        for (int i=1; i<members; i++)
            extraHeight += getComponent(i).getPreferredSize().height + 5;

    **The `10`s are `HGAP*2` and `VGAP*2` written as literals**, and the `+5` per
    component is `VGAP` written as a third — which is why the loop's total is exactly
    `slider_height` and is spelled as that here rather than as a second sum.

    **`if (extraHeight==20) extraHeight = 42` fires on `insets.top+insets.bottom==10`
    and on nothing else**, which is narrower than it looks and was got wrong here once:
    an all-zero inset gives 10, not 20. The sum is 50 on this desktop
    (`FRAME_INSETS`' 42 top with `TEXT_GAP` in it, 8 bottom) and 11 on PyFiji's
    frameless window, so **neither window reaches it** — the state that would is a
    5-and-5 decoration with `textGap` zeroed, which is what `ImageWindow.java:49` does
    to a `centerOnScreen` window. Transcribed rather than dropped, and its inputs
    asserted in `tests/test_zoom.py` rather than its inertness assumed: a guard nobody
    can reach is only inert while the numbers going in are what somebody checked.

    **`insets` is a parameter and not `frame_insets(...)` called here**, which is the
    same argument `gui.center` makes for taking its `bounds`: two windows answer this
    function and they have different decoration. `ImageWindow` below passes AWT's;
    `ui/image_window.ImageWindow` passes its own, and neither is the other's default.
    """
    top, left, bottom, right = insets                           # :553
    extra_w = left + right + 2 * HGAP                           # :554
    extra_h = top + bottom + 2 * VGAP                           # :555
    if extra_h == 20:                                           # :556
        extra_h = 42
    return extra_w, extra_h + band                              # :557-563


def maximum_bounds(img_w, img_h, insets, max_window, band=0):
    """ImageWindow.getMaximumBounds, ImageWindow.java:515-550 — where `Maximize` goes.

        if (iAspectRatio/((double)maxWindow.width/maxWindow.height)>0.75) {
            maxWindow.y += 22;  // uncover ImageJ menu bar
            maxWindow.height -= 22;
        }
        double maxWidth  = maxWindow.width  - extraSize.width;
        double maxHeight = maxWindow.height - extraSize.height;
        if (iAspectRatio>=mAspectRatio) { mag = maxWidth/width;   wWidth=maxWindow.width;  wHeight=(int)(height*mag+extraSize.height); }
        else                            { mag = maxHeight/height; wHeight=maxWindow.height; wWidth=(int)(width*mag+extraSize.width); }
        int xloc = (int)(maxWidth-wWidth)/2;
        if (xloc<maxWindow.x) xloc = maxWindow.x;
        if (xloc>maxWindow.x+maxWindow.width-wWidth) xloc = maxWindow.x;
        wWidth  = Math.min(wWidth,  maxWindow.x-xloc+maxWindow.width);
        wHeight = Math.min(wHeight, maxWindow.height);
        return new Rectangle(xloc, maxWindow.y, wWidth, wHeight);

    Returns `(x, y, w, h)` — a *request*, not the answer. `maximize` sets the frame to
    it and then `fitToWindow` and `pack()` decide the magnification and the final size,
    which is why the rectangle this returns is 1400 px wide on #43's 64x64 specimen
    where the recorded `img.win` is 1336.

    **The 22 px is the difference between the two specimens.** `0.75` compares the
    image's aspect to the work area's: 64x64 gives `1.000/1.839 = 0.544` and does not
    uncover the menu bar, 96x64 gives `1.500/1.839 = 0.816` and does — which is exactly
    why the two rows recorded `y=0` and `y=22`. One constant, two cells, opposite
    answers; a reading that dropped it would have got specimen A right.

    **`(int)(maxWidth-wWidth)/2` casts before it divides**, so it is Java integer
    division on a truncated double and not `(int)((maxWidth-wWidth)/2)`. The two agree
    on this desktop; `int(v / 2)` is written rather than `v // 2` because Java truncates
    toward zero and `//` floors, and `xloc` is negative whenever the window is wider
    than the work area.

    **`xloc` is clamped twice and the second clamp cannot fire after the first.**
    `:545`'s test is `xloc > maxWindow.x + maxWindow.width - wWidth`, and `:542` has
    already set `xloc` to at most `(maxWidth-wWidth)/2` — reproduced as written.
    """
    mx, my, mw, mh = max_window
    if img_w / img_h / (mw / mh) > 0.75:                        # :523
        my += 22                                               # :524
        mh -= 22                                               # :525
    extra_w, extra_h = extra_size(insets, band)                # :527
    max_width = mw - extra_w                                   # :528
    max_height = mh - extra_h                                  # :529
    m_aspect = max_width / max_height                          # :530
    if img_w / img_h >= m_aspect:                              # :533
        fit = max_width / img_w                                # :534
        w_width = mw                                           # :535
        w_height = int(img_h * fit + extra_h)                  # :536
    else:                                                      # :537
        fit = max_height / img_h                               # :538
        w_height = mh                                          # :539
        w_width = int(img_w * fit + extra_w)                   # :540
    xloc = int(int(max_width - w_width) / 2)                    # :542
    if xloc < mx:                                              # :543-544
        xloc = mx
    if xloc > mx + mw - w_width:                               # :545-546
        xloc = mx
    w_width = min(w_width, mx - xloc + mw)                     # :547
    w_height = min(w_height, mh)                               # :548
    return xloc, my, w_width, w_height                         # :549


class ImageWindow(awt_listener.ListenerRegistries):
    """TRANSCRIPTION — ij/gui/ImageWindow.java as far as `ij.plugin.Zoom` can see it.

    **Not the window PyFiji shows.** `ui/image_window.ImageWindow` is that, and it is
    frameless (see `window_height`); this one carries AWT's decoration, its
    small-image margins and its 22 px menu-bar uncover, so #43's recorded `img.win`
    cells can be asserted against a **derivation** rather than against a copied string.
    That is the split the section above this one already states for `frame_size`, made
    into an object because `image_canvas.ImageCanvas` needs to *call* the window: six
    methods, and `canEnlarge` alone reads four of them.

    Both classes satisfy one protocol and neither approximates the other:

        get_image_plus()         `getImagePlus`, ImageWindow.java:468-470
        bounds()                 the frame rectangle, `(x, y, w, h)`
        insets()                 `getInsets(true)`  — small-image margins included
        bare_insets()            `getInsets(false)` — the one caller is `fitToWindow`
        get_slider_height()      `getSliderHeight`, ImageWindow.java:742-744
        max_window_bounds()      `GUI.getMaxWindowBounds(this)`
        canvas_location()        the canvas's origin inside the frame
        initial_magnification()  `getInitialMagnification`, :253-255
        pack()                   `ImageLayout.preferredLayoutSize`, applied
        update_image(imp)        `updateImage`, :484-504
        maximize()               `:575-581`
        set_location(x, y)       `java.awt.Component.setLocation` — move, keep the size
        to_front()               `java.awt.Window.toFront`
        set_extended_state(s)    `java.awt.Frame.setExtendedState`
        close()                  `close()`, :415-466
        add_window_listener      `java.awt.Window`'s registry, and five more
        add_mouse_wheel_listener   — see `awt_listener.ListenerRegistries`
        add_focus_listener

    **`get_image_plus` arrived with [#613](https://github.com/aseeber/PyFiji/issues/613)**
    and is listed first because it is the only member that is not a question about geometry,
    an event registry or a lifecycle: it is the back-reference `WindowManager` walks when
    `Window ▸ Put Behind [tab]` hands a window to `IJ.selectWindow`. See the method.

    **The six before it arrived with [#614](https://github.com/aseeber/PyFiji/issues/614)**, and
    they are `java.awt`'s rather than `ImageWindow`'s for the same reason the three before
    them were: `ImageWindow extends java.awt.Frame`, so `addWindowListener`,
    `addMouseWheelListener` and `addFocusListener` have no line number in ij1's own file.
    `Orthogonal_Views.java:172-174` registers one object on all three. They are mixed in
    rather than written out, and all six of `Component`'s are given to the window because
    the JDK gives all six to every `Window` — see that class's own docstring for why a
    registry only where somebody has used one would measure this port's history.

    **`close` arrived with [#501](https://github.com/aseeber/PyFiji/issues/501)** and it is
    the first member of this protocol that is not a question about geometry — which is why
    its decision and its preference guard are the two free functions above rather than
    methods: a third implementation (`command_survey._Window`) has to answer the same call
    and has neither a screen nor a canvas.

    **The last three before it arrived with
    [#326](https://github.com/aseeber/PyFiji/issues/326)** —
    `ij.plugin.WindowOrganizer` is the first command that moves a window it did not open,
    and all three are `java.awt` rather than `ImageWindow`, which is why none of them has a
    line number in ij1's own file.

    **The state is the frame's origin and the selectors, and nothing else** — every
    size question is arithmetic over the canvas's `dst_width`/`dst_height` and the
    image, so there is no size field here to fall out of step with the canvas.
    """

    def __init__(self, imp, location=(0, 0), max_window=(0, 0, 2560, 1392),
                 selector_heights=(), initial_mag=1.0):
        self.imp = imp
        self.x, self.y = location
        self.max_window = max_window
        #: `ScrollbarWithLabel.getPreferredSize().height` per selector — `()` for a
        #: plain `ImageWindow` and `(17,)` for the 17-slice stack #43 measured on.
        self.selector_heights = tuple(selector_heights)
        #: `initialMagnification`, ImageWindow.java:27 — written once, by
        #: `setLocationAndSize`'s `:231-232`, and only when the fit stepped below 1.
        #: `place_window` is the function that decides it.
        self.initial_mag = initial_mag
        #: `ImageWindow.ic`. Set by the caller so the two can refer to each other;
        #: `ImageCanvas` takes the window in its own constructor.
        self.canvas = None
        #: `None` while the frame is whatever the layout says; a `(w, h)` while
        #: `setBounds`/`setSize` is overruling it. See `set_bounds`.
        self._forced = None
        #: How many times `to_front` has been called. `java.awt.Window` keeps no such
        #: field — this class has no screen to raise anything on, so the call is recorded
        #: instead. See `to_front`.
        self.fronted = 0
        #: `java.awt.Frame.getExtendedState()`, which starts `NORMAL` for a frame nobody
        #: has maximised.
        self.extended_state = NORMAL
        #: `ImageWindow.closed`, ImageWindow.java:29 — written by `close()` at `:446` and
        #: read by `isClosed()` (`:673-675`), whose one caller in ij1 is
        #: `WindowManager.setCurrentWindow`'s deadlock guard (`WindowManager.java:32`).
        self.closed = False

    # -- the protocol ------------------------------------------------------
    def get_canvas(self):
        """getCanvas, ImageWindow.java:506-508 — the field the constructor's caller set."""
        return self.canvas

    def get_image_plus(self):
        """getImagePlus, ImageWindow.java:468-470 — `return imp`.

        [#613](https://github.com/aseeber/PyFiji/issues/613), and the first member of the
        protocol above asked by `WindowManager` rather than by a canvas, a layout or a
        row: `setCurrentWindow:32` asks it inside the deadlock guard, `:41` for
        the outgoing image's `trimProcessor`/`saveRoi`, and `:54` for the `Recorder` line.

        The field has been here since this class's first line and ij1's accessor over it
        had no caller until now; it is added rather than left to `.imp` because the other
        two implementations answer it as a method (`ui/image_window.ImageWindow` already
        did, `command_survey._Window` gained it on the same commit) and a protocol whose
        members are attributes in one implementation is the defect `bounds` was.
        """
        return self.imp

    def bounds(self):
        """`java.awt.Window.getBounds()` — the frame, decoration included.

        **Derived, unless somebody forced it.** `pack()` is what normally sets an
        `ImageWindow`'s size and it is a pure function of the canvas, so there is
        nothing to store; `setBounds`/`setSize` are the two calls that overrule the
        layout, and `set_bounds` below is where that override lives and where the
        reason it is not merely a cached size is written down.
        """
        if self._forced is not None:
            return (self.x, self.y, *self._forced)
        w, h = packed_frame_size(
            self.imp.width, self.imp.height, self.canvas.magnification,
            self.canvas.dst_width, self.canvas.dst_height, self.selector_heights)
        return self.x, self.y, w, h

    def insets(self):
        """getInsets() -> getInsets(true), ImageWindow.java:257-259."""
        return frame_insets(self.imp.width, self.imp.height,
                            self.canvas.magnification)

    def bare_insets(self):
        """getInsets(false), ImageWindow.java:264-278 with `includeSmallImageMargins`
        false — `super.getInsets()` plus `textGap` on the top and nothing else."""
        top, left, bottom, right = FRAME_INSETS
        return top + TEXT_GAP, left, bottom, right             # :276

    def get_slider_height(self):
        """getSliderHeight, ImageWindow.java:742-744 — `StackWindow`'s accumulated band.

        `get_` rather than the bare name because the module already has a *function*
        called `slider_height`, which is what this returns — and because
        `ui/image_window.ImageWindow` keeps `slider_height` as ij1's own **field**
        (`ImageWindow.java:35`). One protocol, two implementations, and the method has
        to be spellable on both.
        """
        return slider_height(self.selector_heights)

    def max_window_bounds(self):
        """`GUI.getMaxWindowBounds(this)` — the work area of this window's screen.

        A value the caller supplies, exactly as `gui.center` takes its `bounds`: the
        composite of `GraphicsConfiguration.getBounds()` and `Toolkit.getScreenInsets()`
        is the toolkit's to report and Qt reports the same rectangle. See `ij1/gui.py`.
        """
        return self.max_window

    def canvas_location(self):
        """`ImageCanvas.getLocation()` — `ImageLayout.moveComponents`' placement.

        `insets.left+HGAP, insets.top+VGAP`, which is what makes `canEnlarge`'s first
        arm unreachable for a packed window: its test is `loc.x > insets.left+5` and
        `HGAP` is 5. Named there; derived here.
        """
        top, left, _bottom, _right = self.insets()
        return left + HGAP, top + VGAP

    def initial_magnification(self):
        """getInitialMagnification, ImageWindow.java:253-255."""
        return self.initial_mag

    def pack(self):
        """`Window.pack()` — take the layout's preferred size, keeping the origin.

        Which here means *stop forcing a size*: `bounds()` derives the preferred size
        on demand, so packing is the removal of an override rather than an assignment.
        It is a real method and not a no-op because ij1 calls it in five places inside
        the zoom ladder, and `Zoom.setZoom` is the one path that deliberately does
        **not** — see `set_bounds`.
        """
        self._forced = None

    def update_image(self, imp):
        """updateImage, ImageWindow.java:484-504 — the frame re-packs around a resized image.

            if (imp!=this.imp) throw new IllegalArgumentException("imp!=this.imp");
            this.imp = imp;
            ic.updateImage(imp);
            setLocationAndSize(true);
            if (this instanceof StackWindow) { ... add or remove the band ... }
            pack();

        `ImagePlus.setStack` is what calls it, and only when the new slices are a
        different size from the old ones (`ImagePlus.java:879-880`). That is the whole of
        why `Image ▸ Transform ▸ Bin...`'s recorded frame **grows** as its image shrinks:
        `frame_size(64, 64, 1.0, (17,))` is `170x146` and `frame_size(32, 32, 1.0, (17,))`
        is `202x114`, because `small_image_margins` pads anything under `MIN_WIDTH` out to
        it. `docs/wayfinder/binner-rows.md` §4 is the reading, and both numbers are the
        cell's (`command-effects.tsv:224`).

        **`this instanceof StackWindow` is a distinction this class does not draw**, so
        the band block runs unconditionally. ij1 reaches it only for a window that already
        is a `StackWindow`, because `setStack` **replaces** a plain window with one
        (`ImagePlus.java:867-873`) before it can get here — and that replacement is the
        arm `ImagePlus.set_stack` names as absent. Running the block always is the nearer
        of the two available answers: it ends with the band the replacement would have
        built, rather than with no band at all.

        `setLocationAndSize(true)`'s own body is a named absence and it is one half of the
        method rather than all of it. `:245-246` skips the move under `updating`, so the
        origin is not in question; what is missing is the zoom-out fit at `:220-235`,
        which reads the cascade statics `xbase`/`ybase` (`:224`) — and those live on
        `WindowCascade`, which this class does not hold and `place_window` is the function
        that takes. It changes nothing for an image that got smaller and everything for
        one that got bigger than the work area, so a row that enlarges an image owes it.

        `repaint()` and the three `maxBounds` lines (`:500-503`) are `java.awt.Frame`'s
        and have no state here; `extended_state` is the only maximise field this class
        keeps and `setMaximizedBounds` does not write it.
        """
        if imp is not self.imp:                                  # :485-486
            raise ValueError("imp!=this.imp")
        self.imp = imp                                           # :487
        self.canvas.update_image(imp)                            # :488
        stack_size = imp.stack_size()                            # :492
        n_scrollbars = len(self.selector_heights)                # :493
        if stack_size == 1 and n_scrollbars > 0:                 # :494-495
            self.selector_heights = ()
        elif stack_size > 1 and n_scrollbars == 0:               # :496-497
            self.selector_heights = (SELECTOR_HEIGHT,) * len(scrollbar_axes(
                stack_size, imp.n_channels, imp.n_slices, imp.n_frames,
                imp.open_as_hyperstack, imp.composite))
        self.pack()                                              # :499

    def maximize(self):
        """maximize, ImageWindow.java:575-581, and `setLocationAndSize`, `:727-731`.

            Rectangle rect = getMaximumBounds();
            setLocationAndSize(rect.x, rect.y, rect.width, rect.height);
            ... which is: setBounds(...); getCanvas().fitToWindow(); pack();

        **The requested rectangle is not the answer**, and the two differ by more than
        rounding: on #43's 64x64 specimen `maximum_bounds` asks for 1400x1392 and the
        recorded frame is 1336x1392, because `fitToWindow` picks the magnification from
        the *bare* insets and `pack()` then re-measures with the small-image margins
        back in. Three steps, and only the first is this method's own arithmetic.

        The OSX/Java-8 guard at `:576-577` is `IJ.isMacOSX() && IJ.isJava18()`, both
        false under ADR 0001's pinned platform.
        """
        x, y, w, h = maximum_bounds(
            self.imp.width, self.imp.height, self.insets(),
            self.max_window, self.get_slider_height())           # :578
        self.set_bounds(x, y, w, h)                             # :728
        self.canvas.fit_to_window()                             # :729
        self.pack()                                             # :730

    def set_bounds(self, x, y, width, height):
        """`setBounds` — move the frame and **override** the layout's size.

        The override is the whole point and the two callers use it differently.
        `maximize` sets a size, lets `fitToWindow` measure it, and then `pack()`s —
        so the forced rectangle lives for one read. `Zoom.setZoom`'s area-selection
        branch sets one and **never packs** (`Zoom.java:222-223` returns), which is
        why that row's recorded frame is the requested 32+insets+10 rather than
        anything the layout would choose — and, on this platform, why it is
        `MIN_FRAME_WIDTH` instead of either.

        A cached size would model the first caller and lose the second, because the
        cache would go stale the next time the canvas changed and nothing would say so.
        """
        self.x, self.y = x, y
        self._forced = (width, height)

    def set_size(self, width, height):
        """`Window.setSize` — `setBounds` at the current origin, with the platform floor.

        `MIN_FRAME_WIDTH` is applied here and nowhere else: it is Win32's minimum
        tracking width, which the peer imposes on any size a `Frame` asks for, and this
        is the only call in the zoom ladder that asks for one small enough to meet it.
        """
        self.set_bounds(self.x, self.y, max(width, MIN_FRAME_WIDTH), height)

    # -- java.awt, as ij.plugin.WindowOrganizer sees it (#326) --------------
    def set_location(self, x, y):
        """`java.awt.Component.setLocation(int,int)` — move, and **do not touch the size**.

        The distinction from `set_bounds` is the whole of why this is a separate method:
        `set_bounds` forces a size the layout then stops deciding (see its docstring), and
        `WindowOrganizer` deliberately does not — it moves each window and lets it keep
        whatever the layout gave it, then shrinks the *canvas* if the frame is still too
        wide for its tile (`WindowOrganizer.java:112-115`). A `set_bounds(x, y, *size)`
        here would read identically today and freeze the frame the moment `zoomOut` packed
        it smaller.
        """
        self.x, self.y = x, y

    def get_location(self):
        """`java.awt.Component.getLocation()` — return the window's `(x, y)` origin."""
        return (self.x, self.y)

    def to_front(self):
        """`java.awt.Window.toFront()` — **counted, because there is nothing else to do**.

        This class models a window without a screen, so raising it can only be recorded.
        The counter is not decoration: `showAll` raises every image window and `tileWindows`
        and `cascadeWindows` raise each one they move (`WindowOrganizer.java:116,157,176`),
        and a test with no toolkit has no other way to tell "the row walked the list" from
        "the row returned early". `ui/image_window.ImageWindow.to_front` is the arm that
        reaches a screen.

        **What the count is not is an oracle for Fiji.** #172 measured `toFront` as
        invisible to every in-JVM accessor — see `imagej.to_front` — so this number can be
        checked against PyFiji's own transcription and never against a reference cell.
        """
        self.fronted += 1

    def set_extended_state(self, state):
        """`java.awt.Frame.setExtendedState(int)` — `NORMAL` un-maximises and un-iconifies.

        `WindowOrganizer` calls it with `Frame.NORMAL` and nothing else, on every window it
        is about to place (`:111`, `:142`), because a maximised frame ignores `setLocation`.
        Recorded here for the same reason `to_front` is: the state of a window nobody is
        showing is whatever it was last told.
        """
        self.extended_state = state

    def close(self):
        """ImageWindow.close, ImageWindow.java:415-466 — ij1's own *"Removes this window from
        the window list and disposes of it. Returns false if the user cancels the 'save
        changes' dialog."*

        The statements, in ij1's order, with what each one is here:

            :416-417  isRunning = running||running2; running = running2 = false
            :418-421  the two `imp==null` guards and the 500 ms wait
            :419-427  the `changes` decision            `prompts_before_closing`
            :428-445  the YesNoCancelDialog and FileSaver  `raise_save_prompt`
            :446      closed = true
            :447-450  the xloc/yloc reset when the last window goes
            :451      WindowManager.removeWindow(this)
            :452-453  the quitting early return
            :454-460  Prefs.saveLocation                `save_location_reached`
            :461      dispose()
            :462-464  imp.flush(); imp = null

        **`dispose()` is the one statement the three implementations do not share**, which
        is why this method is written out on each of them rather than factored into a
        function taking a callback: there is nothing to dispose here (this class models a
        window with no screen, exactly as `to_front` says), so `:461` is the field write at
        the end and the widget end does the hiding.

        **`running2` is not a field of this class**, and that is `ui/image_window.py`'s
        reading: it moved to the `ImagePlus` as `animating`, because `Animator`'s loop
        condition has to read it from `ij1/`. `running` — set false by Escape or by this
        method — has no counterpart at all; `IJ.escape_pressed` is the flag PyFiji's canvas
        writes instead. So `:416`'s disjunction is one term here, and `:420`'s `IJ.wait(500)`
        is **unreachable**: `Animator.start_animation` runs its loop on the calling thread
        (`ij1/animator.py`), so nothing can be animating while a close is in progress, where
        ij1's loop is a second thread this wait exists to let finish.

        `:447-450` zeroes the cascade's `xloc`/`yloc` when the window count reaches zero.
        `image_window.WindowCascade` holds those two here, and it is not reachable from the
        window — `precondition` builds one per run and `resetWindowCascade` (`:648-655`) is
        the door ij1 gives it. Named rather than wired, because a window that reset a
        cascade it does not hold would be reaching past the seam #295 drew.

        `:452-453`'s `ij.quitting()` early return is the third of this method's three
        `IJ.getInstance()` reads and is false for the same reason the first one is true.
        """
        from pyfiji.ij1 import macro
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        imp = self.imp
        # `:416-417`. The read is before the write, so a window closed twice cannot report
        # the first close's animation as the second's.
        is_running = imp is not None and imp.animating
        if imp is not None:
            imp.animating = False                         # :417
        if imp is None:                                   # :418
            return True
        if is_running:                                    # :420
            IJ.wait(500)
        if prompts_before_closing(imp, HAS_APPLICATION,   # :422-428
                                  macro.is_batch_mode(), IJ.macro_running()):
            if not raise_save_prompt(imp, self):          # :429-445
                return False
        self.closed = True                                # :446
        # `:447-450` — the cascade reset. See the docstring.
        WindowManager.remove_image(imp)                   # :451, the ImageWindow arm
        WindowManager.set_window(None)                    # :451 -> :403
        # `:454-460`. `bounds()` is derived from the canvas the *caller* attached
        # (`__init__`), so a window a derivation built without one has no rectangle to read
        # — that guard is this class's and not ij1's, and `ui/image_window` needs none.
        if self.canvas is not None:
            save_location_reached(self.bounds(), self.max_window[2],
                                  self.max_window[3], IJ.macro_running())
        # `:461`'s `dispose()` — nothing to dispose. See the docstring.
        imp.flush()                                       # :462-463
        self.imp = None                                   # :464
        return True                                       # :465


def cascade_base(main_bounds, max_window, img_w):
    """ImageWindow.setLocationAndSize's `ij!=null` branch, ImageWindow.java:186-205.

        Rectangle ijBounds = ij.getBounds();
        if (ijBounds.y-maxWindow.x<maxWindow.height/8) {
            xbase = ijBounds.x;
            if (xbase+width>maxWindow.x+maxWindow.width) {
                xbase = maxWindow.x+maxWindow.width - width - 10;
                if (xbase<maxWindow.x)
                    xbase = maxWindow.x + 5;;
            }
            ybase = ijBounds.y + ijBounds.height + 5;
        } else { ... centre it instead ... }
        xbase = Math.max(xbase, maxWindow.x);
        ybase = Math.max(ybase, maxWindow.y);

    **Under the main window, five pixels down.** That is the whole rule when ImageJ's
    frame is near the top of its screen, and on the team's desktop it is:
    `dialogpos-env.tsv` records the frame at `1552,0 625x116`, so the base is
    `(1552, 121)` — which is exactly what `command-effects-env.tsv` recorded ij1
    deriving for itself, *"window location pinned at 1552,121"*.

    **`ijBounds.y - maxWindow.x` compares a y against an x**, and it is not a
    transcription slip. Both are 0 on this desktop so the guard passes, and on any
    single-screen desktop `maxWindow.x` is 0 too — but drag ImageJ onto a monitor at
    x=2560 and the test becomes `0 - 2560 < 174`, still true for a different reason.
    It reads as though `maxWindow.y` were meant. Reproduced as written.

    **THE `:190-194` CLAMP IS LIVE, AND #57 IS WHAT MADE IT SO.** This docstring used to
    say it *"cannot fire for any measured row: the widest sample is 121 px"*, which was
    true of #49's eleven and false the moment `File ▸ Open Samples` grew a wide image.
    `Embryos` is 1600 px, `Tree Rings` 1796, `Particles` 2000 and `Nile Bend` 4200 — and
    the four rows' recorded `img.win` x-coordinates are 950, 754, 550 and **5**, none of
    them the cascade's 1552. So the clamp is not a corner: it decides where four of the
    submenu's thirty-six rows open.

    The arithmetic, and it is two steps rather than one. `1552 + 1600 = 3152` overflows a
    right edge of 2560, so the base is pulled to `2560 - 1600 - 10 = 950`. For `Nile Bend`
    that first step gives `2560 - 4200 - 10 = -1650`, which is left of `maxWindow.x`, so
    the **second** step takes over and puts it at `maxWindow.x + 5 = 5`. An image wider
    than the whole work area therefore opens flush left with a 5 px margin rather than
    at a negative x — and only `Nile Bend` shows it, which is why the two steps needed a
    row each to be evidence rather than one row and a plausible reading.

    **`img_w` is required and has no default, which is the thirty-third caution applied to
    this function rather than merely recorded in it.** A default of 0 would have made the
    clamp opt-in, and *"0 + xbase can never overflow"* is itself an inertness claim resting on
    the main window being at x=1552 — the twenty-eighth caution records a monitor at x=2560,
    where `mx + mw` is a different number. Every `src/` caller has the width in hand
    (`next_location` passes it), so a default would have served nothing but the tests, and a
    test that omits the width should say `0` where a reader can see it.
    `:193`'s stray double semicolon is ij1's.

    **The clamp reads the image's width and the fitting loop then reads the clamped base**,
    so the order is load-bearing: `Nile Bend` fits to 0.25 against `xbase = 5`, and against
    the unclamped 1552 it would have gone one rung further down.
    """
    ij_x, ij_y, _ij_w, ij_h = main_bounds
    mx, my, mw, mh = max_window
    if ij_y - mx < mh // 8:                                    # :188
        xbase, ybase = ij_x, ij_y + ij_h + 5                   # :189, :195
        if xbase + img_w > mx + mw:                            # :190
            xbase = mx + mw - img_w - 10                       # :191
            if xbase < mx:                                     # :192
                xbase = mx + 5                                 # :193
    else:
        raise NotImplementedError(
            "ImageWindow.java:196-199 centres the cascade when the main window is "
            "more than a eighth of the work area down its screen. No reference has "
            "measured Fiji in that state")
    return max(xbase, mx), max(ybase, my)                      # :204-205


def place_window(cascade, img_w, img_h, window_count, main_bounds, max_window,
                 selector_heights=()):
    """setLocationAndSize's remainder, ImageWindow.java:210-246 — one window's bounds.

    Returns `((x, y, w, h), mag)`: the frame rectangle #43's reference records as
    `img.win`, and the magnification it records as `img.mag`.

        screenHeight = maxWindow.y+maxWindow.height-sliderHeight;   // :220
        screenWidth  = maxWindow.x+maxWindow.width;                 // :221
        ... the fitting loop ...                                    // :223-229
        if (y+height*mag>screenHeight) y = ybase;                    // :236-237
        pack();                                                     // :244
        setLocation(x, y);                                          // :246

    **`sliderHeight` is 0 here every time**, which `initial_mag` already explains:
    `StackWindow`'s constructor calls `super(imp, ic)` — and so this — *before*
    `addScrollbars` sets the field (`StackWindow.java:28-29`), so the band a stack is
    about to grow is not reserved when its fit is decided. Passing `max_window`'s
    height unreduced is that, not an omission.

    **`:236-237` clamps `y` and never `x`**, and it re-reads `ybase` rather than
    stepping the cascade — so a window pushed off the bottom lands back at the top of
    the column while `xloc` keeps marching right. No measured row reaches it (the
    tallest sample frame is 236 px against a 1392 px work area) and it is transcribed
    because the asymmetry is the kind a reading invents symmetry for.

    Not transcribed: `:231-235`'s `ic.setSize`/`setMagnification`, which is the canvas's
    business, and `:238-243`'s `Prefs.open100Percent` branch — the preference is clear
    on the team's install and turning it on would undo the whole fit.
    """
    x, y = cascade.next_location(img_w, window_count, main_bounds, max_window)
    mx, my, mw, mh = max_window
    screen_h = my + mh                                         # :220
    screen_w = mx + mw                                         # :221
    mag = initial_mag(img_w, img_h, screen_w, screen_h,         # :223-229
                      cascade.xbase, cascade.ybase)
    if y + img_h * mag > screen_h:                              # :236
        y = cascade.ybase                                       # :237
    next_loc = take_next_location()                             # :140-144
    if next_loc is not None:                                    # :140
        x, y = next_loc                                         # :141
    return (x, y, *frame_size(img_w, img_h, mag, selector_heights)), mag


class WindowCascade:
    """ImageWindow's four location statics, ImageWindow.java:41-45 and :177-218.

    **Static, so it is per application and not per window** — which is what makes a
    row's `img.win` depend on how many windows preceded it, and why #43's reference
    resets these before every command
    (`command_effects.js`'s `resetWindowCascade`). Held as an object here rather than
    as module globals so a test can have its own; the application has one.

        if (WindowManager.getWindowCount()<=1) xbase = -1;                  // :177
        if (width>maxWindow.width/2 && xbase>maxWindow.x+5+XINC*6) xbase=-1;// :179
        if (xbase==-1) { count = 0; ...; xloc = xbase; yloc = ybase; }      // :181
        int x = xloc; int y = yloc;                                         // :210
        xloc += XINC; yloc += YINC; count++;                                // :212-214
        if (count%6==0) { xloc = xbase; yloc = ybase; }                     // :215-218

    **`getWindowCount()<=1` counts the window being placed.** `ImageWindow`'s
    constructor calls `WindowManager.addWindow(this)` at `:103`, *before*
    `setLocationAndSize` at `:130`, so the first window sees a count of 1 and restarts
    the cascade while the second sees 2 and steps. Get the order wrong and every image
    lands on top of the first — which is the trap: the reset reads like "no windows
    open" and means "this is the only one".

    That ordering is what produces `Bat Cochlea Volume`'s measured position. Three
    windows open in turn — `second`, `s.tif`, then the sample — so the sample is the
    third step from the base and lands at `1552+2*12, 121+2*16` = `1576,153`.

    `:215-218`'s wrap after six is what stops a long session marching off the screen;
    `:179`'s second reset does the same for an image wider than half the work area, and
    neither can fire on the reference's three-window rows.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        """ij1's own `xbase = -1` sentinel (`:181`), plus the three it guards.

        Not a method ij1 has — it resets these by *opening a window* — but it is the
        state `command_effects.js` sets by reflection before each row, and the only way
        a test can start from a known cascade.
        """
        self.xbase = -1
        self.ybase = 0
        self.xloc = 0
        self.yloc = 0
        self.count = 0

    def next_location(self, img_w, window_count, main_bounds, max_window):
        """The `(x, y)` the next window goes at, advancing the cascade.

        `window_count` is `WindowManager.getWindowCount()` **including** the window
        being placed — see the class docstring on why.

        **`main_bounds` rather than a precomputed base, and #57 is why.** ij1 computes
        the base *inside* the reset block (`:186-205`) using the width of the image being
        placed, and the `:190-194` clamp reads that width — so a base computed once by the
        caller is only correct while every image is narrow enough for the clamp to be
        inert. Four of `File ▸ Open Samples`' rows are not.
        """
        if window_count <= 1:                                  # :177-178
            self.xbase = -1
        mx, _my, mw, _mh = max_window
        if img_w > mw // 2 and self.xbase > mx + 5 + XINC * 6:  # :179-180
            # **The second reset, and it is what puts a wide image somewhere else
            # entirely.** An image wider than half the work area whose base has already
            # marched past six cascade steps restarts the cascade — and because the
            # restart recomputes the base *with this image's width*, the clamp above
            # applies. `Embryos`, `Tree Rings`, `Particles` and `Nile Bend` all take it,
            # which is why their `img.win` x is not 1552.
            self.xbase = -1
        if self.xbase == -1:                                   # :181
            self.count = 0                                     # :182
            self.xbase, self.ybase = cascade_base(             # :183-205
                main_bounds, max_window, img_w)
            self.xloc, self.yloc = self.xbase, self.ybase      # :207-208
        x, y = self.xloc, self.yloc                            # :210-211
        self.xloc += XINC                                      # :212
        self.yloc += YINC                                      # :213
        self.count += 1                                        # :214
        if self.count % 6 == 0:                                # :215
            self.xloc, self.yloc = self.xbase, self.ybase      # :216-217
        return x, y


def draws_border(canvas_w, canvas_h):
    """ImageWindow.paint, ImageWindow.java:404-411:

        int extraWidth = MIN_WIDTH - r.width;
        int extraHeight = MIN_HEIGHT - r.height;
        if (extraWidth<=0 && extraHeight<=0 && !Prefs.noBorder && !IJ.isLinux())
            g.drawRect(r.x-1, r.y-1, r.width+1, r.height+1);

    So the border is suppressed for a canvas narrower than 128 or shorter than
    32 — a small image gets no border at all. The Linux branch and Prefs.noBorder
    are both resolved by ADR 0001 (Windows, and the pref is dead code per the
    ticket that pinned the platform).
    """
    return MIN_WIDTH - canvas_w <= 0 and MIN_HEIGHT - canvas_h <= 0
