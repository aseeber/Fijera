"""TRANSCRIPTION — ij/process/ShortProcessor.java, 16-bit pixels to screen."""

import numpy as np


def to_display(img16, dmin, dmax):
    """ShortProcessor.create8BitImage, ShortProcessor.java:125 — apply the
    display range and produce the 8-bit image actually drawn.

    Two things to keep exactly:

      scale = 256.0/(max-min+1)     NOT 255/range. The +1 and the 256 both
                                    matter; using 255/range shifts every grey
                                    level by up to one step, which is visible as
                                    banding on a smooth gradient.
      value*scale + 0.5             then clamp to 255 — round-half-up, applied
                                    after scaling, not before.

    The display range is a LUT rewrite and never a pixel change (trap #2): the
    16-bit data is untouched, so widening the range back recovers everything.
    8-bit and 32-bit use two *different* formulas, not this one.
    """
    scale = 256.0 / (dmax - dmin + 1)
    v = img16.astype(np.int32) - int(dmin)
    np.clip(v, 0, None, out=v)
    v = (v * scale + 0.5).astype(np.int32)
    return np.clip(v, 0, 255).astype(np.uint8)
