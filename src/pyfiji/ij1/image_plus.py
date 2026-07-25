"""TRANSCRIPTION — ij/ImagePlus.java.

ij1's central image type: pixels, plus the stack, plus the display range, plus
the ROI, plus the window. Only the window-title formatting is transcribed so far
— the data model itself is an open decision (see the PyFiji issue on whether
PyFiji follows ImagePlus's 2D-slice-plus-stack shape or ImageJ2's typed
n-dimensional one), and that decision belongs in an ADR, not here.
"""


def title_bar(name, mag):
    """ImagePlus.setTitle, ImagePlus.java:1192 — the window title.

    The magnification is appended only when it is not 100%, and the digit rule is
    `digits = 0 if percent > 100 or percent is integral else 1`. So 200% prints
    as "(200%)", 50% as "(50%)", and 33.333% as "(33.3%)".
    """
    if mag == 1.0:
        return name
    pct = mag * 100
    digits = 0 if (pct > 100 or pct == int(pct)) else 1
    return f"{name} ({pct:.{digits}f}%)"
