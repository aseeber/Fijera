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

from pyfiji.ij1.image_canvas import lower_zoom

# ImageWindow.java:18-21
MIN_WIDTH = 128
MIN_HEIGHT = 32
HGAP = 5
VGAP = 5

# ImageWindow.java:40 — the info-line band. Note ImageWindow.java:49 zeroes it
# when centerOnScreen is set, which PyFiji does not do.
TEXT_GAP = 11

# ImageWindow.java:79-82 — `if (IJ.isLinux()) setBackground(ImageJ.backgroundColor);
#                           else setBackground(Color.white);`
# ADR 0001 pins the Windows branch, so: white, not the grey Linux gets.
IMAGE_WINDOW_BG = (255, 255, 255)
IMAGE_WINDOW_FG = (0, 0, 0)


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
             animating=False):
    """ImageWindow.createSubtitle, ImageWindow.java:309-378 — the info line's text.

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

    Still not transcribed: the hyperstack `c:/z:/t:` triple (`StackWindow.java:259-288`
    — hyperstacks are this map's fog), calibrated units (`:344-357`), the inverting-LUT
    suffix (`:375-376`), and the *single-image* label branch (`:327-341`), which quotes
    its label and appends `...` when it truncates where the stack branch does neither.
    """
    parts = []
    if stack_size > 1:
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
                   composite=False):
    """StackWindow.java:84-85 — which letter the z selector's icon carries.

        char label = nChannels>1||nFrames>1?'z':'t';
        if (stackSize==dim[2] && imp.isComposite()) label = 'c';

    **A plain z-stack gets `'t'`, not `'z'`** — both other dimensions are 1, so the
    ternary falls through — and `'t'` is the branch `Icon.paint` sends to
    `drawPlayPauseButton` (`ScrollbarWithLabel.java:177-178`). That is why the
    milestone's stack has a play-pause button and no letter at all: the letters exist
    only on a hyperstack. Measured as `'t'` in #36 rather than reasoned about, because
    a test that pinned `'z'` would be pinning a reading of the intent.
    """
    if stack_size is not None and stack_size == n_channels and composite:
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


def window_height(canvas_h, band):
    """`ImageLayout.preferredLayoutSize`'s height, less the window decoration.

    Frame height is `insets + 2*VGAP + canvas + band`; PyFiji's window is frameless,
    so `insets.top` contributes only its `textGap` term and the sides contribute
    nothing. Verified against all three measured cases with residual 0.
    """
    return TEXT_GAP + 2 * VGAP + canvas_h + band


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
