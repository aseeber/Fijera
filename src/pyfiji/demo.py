"""SCAFFOLDING — a synthetic image, so `--demo` has something to open.

Temporary by construction. It exists because PyFiji cannot read a file yet, and
it goes away when it can: at that point `--demo` should open a real sample, and
this module should be deleted rather than kept as a fixture.

The shape is chosen to match the team's actual data rather than to look pretty —
16-bit, 2048^2, diffraction-limited spots over an illumination falloff. That is
what IJ_Prefs.txt's recent files are: cam0/cam1 two-colour z-stacks as .tif and
.pgm. 2048^2 is also the size the canvas has to stay interactive at, which is
what makes it a useful demo rather than a toy.
"""
import numpy as np


def make_test_image(w=2048, h=2048, seed=7):
    rng = np.random.default_rng(seed)
    img = rng.normal(400, 45, (h, w)).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    img += 900 * np.exp(-(((xx - w * 0.5) / (w * 0.42)) ** 2
                          + ((yy - h * 0.5) / (h * 0.42)) ** 2))
    n = 1200
    cx = rng.integers(6, w - 6, n)
    cy = rng.integers(6, h - 6, n)
    amp = rng.uniform(1500, 18000, n)
    sig = rng.uniform(1.1, 2.4, n)
    for i in range(n):
        x0, x1 = cx[i] - 6, cx[i] + 7
        y0, y1 = cy[i] - 6, cy[i] + 7
        ly, lx = np.mgrid[y0:y1, x0:x1]
        img[y0:y1, x0:x1] += amp[i] * np.exp(
            -(((lx - cx[i]) ** 2 + (ly - cy[i]) ** 2) / (2 * sig[i] ** 2)))
    return np.clip(img, 0, 65535).astype(np.uint16)
