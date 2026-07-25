"""TRANSCRIPTION — ij/gui/ImageWindow.java, the frame around one image.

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

    NOT transcribed, both in the same method:
      - PlotWindow is excluded from the loop entirely and always opens at 100%
        (ImageWindow.java:223).
      - Prefs.open100Percent, if set, zooms back in afterwards
        (ImageWindow.java:238-242), undoing the whole calculation.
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


def subtitle(w, h, bit_depth, stack_size=1, slice_no=1):
    """ImageWindow.createSubtitle, ImageWindow.java:309 — the info line's text.

    Only the plain-image path is transcribed. createSubtitle also handles
    hyperstack channel/slice/frame triples, calibrated units, and composite-mode
    channel labels; none is reachable until stacks exist.
    """
    parts = []
    if stack_size > 1:
        parts.append(f"{slice_no}/{stack_size}; ")
    parts.append(f"{w}x{h} pixels; ")
    parts.append({8: "8-bit", 16: "16-bit", 24: "RGB", 32: "32-bit"}[bit_depth])
    parts.append("; " + image_size_string(w, h, stack_size, bit_depth // 8))
    return "".join(parts)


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
