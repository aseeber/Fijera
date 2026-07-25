"""TRANSCRIPTION — ij/plugin/frame/ContrastAdjuster.java, the B&C window's Auto.

Only autoAdjust is transcribed; the dialog itself is not built yet. It earns its
place early because without it a 16-bit image opens near-black: setting the
display range to the true min..max lets a handful of bright spots stretch the
whole 16-bit range, and every real pixel collapses into the bottom few greys.
"""

import numpy as np

AUTO_THRESHOLD = 5000     # ContrastAdjuster.java:22


def auto_range(img16, auto_threshold=AUTO_THRESHOLD):
    """ContrastAdjuster.autoAdjust, ContrastAdjuster.java:839-878.

    A 256-bin histogram walked in from both ends, skipping bins that are too
    tall as well as those that are too short:

        int limit = stats.pixelCount/10;
        int threshold = stats.pixelCount/autoThreshold;
        ...
        count = histogram[i];
        if (count>limit) count = 0;      // ignore spikes (saturated background)
        found = count>threshold;         // ignore noise

    Then, ContrastAdjuster.java:871-875:

        min = stats.histMin+hmin*stats.binSize;
        max = stats.histMin+hmax*stats.binSize;

    Note that `max` uses hmax's *left* edge, not its right — both ends take the
    bin's lower bound. Getting that wrong widens the range by one bin, which is
    a visible brightness shift on a low-contrast image. (The bake-off prototype
    used the right edge; this is the corrected version.)

    NOT transcribed:
      - `autoThreshold /= 2` (ContrastAdjuster.java:848). ij1 halves the
        threshold on every successive press of Auto, so the button gets more
        aggressive each time you click it and resets only when the window is
        recreated. Exposed here as a parameter rather than hidden state.
      - ShortStatistics' exact binning. ij1 derives histMin/binSize from
        ImageStatistics; the approximation below bins over lo..hi+1 directly.
        Close, but not proven identical — flagged rather than assumed.
    """
    lo, hi = int(img16.min()), int(img16.max())
    if hi <= lo:
        return lo, lo + 1
    hist, edges = np.histogram(img16, bins=256, range=(lo, hi + 1))
    n = img16.size
    threshold, limit = n / auto_threshold, n / 10
    counts = np.where(hist > limit, 0, hist)
    above = np.nonzero(counts > threshold)[0]
    if above.size == 0:
        # ContrastAdjuster.java:869 — if the walk finds nothing (hmax<hmin),
        # ij1 leaves the range alone. Full min..max is the honest equivalent.
        return lo, hi
    dmin, dmax = int(edges[above[0]]), int(edges[above[-1]])
    if dmin == dmax:
        # ContrastAdjuster.java:874 — {min=stats.min; max=stats.max;}
        return lo, hi
    return dmin, dmax
