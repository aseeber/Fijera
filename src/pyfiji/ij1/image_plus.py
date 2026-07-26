"""TRANSCRIPTION — ij/ImagePlus.java, with one declared internal divergence.

**Behaviour here is ij1's, cited line by line. The internal layout is not.**

ij1 carries dimension order and meaning in conventions: `nChannels`/`nSlices`/
`nFrames` as fields, XYCZT ordering by agreement, `getStackIndex` arithmetic
written out, and an `ImageStack` holding a flat `Object[]` of pixel arrays
(`ImageStack.java:16`) that `getProcessor` wraps on demand (`:246`). PyFiji keeps
one canonical **(nT, nZ, nC, H, W)** source instead, per ADR 0007. Two things
follow, and both are why the divergence is worth having:

  * **`c*z*t != stackSize` cannot happen.** ij1 treats that as a repairable
    accident: `setDimensions` silently collapses to `(1, stackSize, 1)`
    (`ImagePlus.java:1264-1270`) and `verifyDimensions` mutates the fields on
    every `getDimensions()` call (`:1351-1364`). Here the shape *is* the source's
    shape, so there is nothing to repair and no `verify_dimensions` at all.
  * **The index arithmetic is derived rather than transcribed.** ij1's
    `getStackIndex` is exactly a C-order flat index into (nT, nZ, nC), so
    `np.ravel_multi_index` computes it and the tests assert the two agree across
    a sweep of shapes instead of trusting a hand-copied formula.

The divergence is confined to layout. Anything observable — the clamping in
`getStackIndex`, `setMinAndMax(0, 0)` meaning *reset*, `reset_display_range`'s
three-way precedence, the one-based positions — is reproduced, and cited.

**There is no processor object.** ij1's `getProcessor` returns an
`ImageProcessor`; PyFiji's `short_processor` and friends are free functions over
arrays, so `plane()` returns the 2-D array itself. Nothing is lost: the canvas
paints one 2-D slice at a time by construction, which is why `ui/canvas.py` has
always taken a plain array.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.lut import Lut, grayscale

# ImagePlus.java:32-45 — the five image types. A closed set, and not derivable
# from a numpy dtype: uint8 backs both GRAY8 and COLOR_256, so the tag carries
# information the array does not. ij1 dispatches on the processor's Java *class*
# plus this field (`getBitDepth`, ImagePlus.java:1376-1392).
GRAY8 = 0
GRAY16 = 1
GRAY32 = 2
COLOR_256 = 3
COLOR_RGB = 4

DTYPE = {
    GRAY8: np.uint8,
    GRAY16: np.uint16,
    GRAY32: np.float32,
    COLOR_256: np.uint8,
    COLOR_RGB: np.uint32,      # ij1 uses int[] packed 0xAARRGGBB
}

# ImagePlus.java:1394-1395 — "RGB images actually use 32 bits per pixel" but
# report 24, so this is not `dtype.itemsize * 8`.
BIT_DEPTH = {GRAY8: 8, GRAY16: 16, GRAY32: 32, COLOR_256: 8, COLOR_RGB: 24}

# ImagePlus.setDefault16bitRange, ImagePlus.java:3193-3197 — the legal values.
# Anything else falls back to 0 rather than raising.
LEGAL_16BIT_RANGES = (0, 8, 10, 12, 14, 15, 16)


def type_for_dtype(dtype) -> int:
    """The image type a dtype implies, where it implies one at all.

    `uint8` is ambiguous — GRAY8 and COLOR_256 share it — so this returns GRAY8
    and an indexed-colour image has to say so. That ambiguity is the reason the
    tag exists; see the module docstring.
    """
    dtype = np.dtype(dtype)
    for t in (GRAY8, GRAY16, GRAY32, COLOR_RGB):
        if dtype == np.dtype(DTYPE[t]):
            return t
    raise ValueError(f"no ij1 image type for dtype {dtype}")


# ---------------------------------------------------------------------------
# PlaneSource — stands in for ij.ImageStack
# ---------------------------------------------------------------------------

class PlaneSource:
    """Where planes come from. Stands in for `ij.ImageStack`.

    ij1 models laziness as a **substitutable slice provider**:
    `VirtualStack extends ImageStack` (`VirtualStack.java:13`) and overrides the
    pixel fetch. That seam is reproduced here rather than invented, and it is
    reachable from the UI — `Import Image Sequence`'s dialog carries a "Use
    virtual stack" checkbox (`FolderOpener.java:603`), which is milestone 2's
    entry point.

    Subclasses declare `shape` as (nT, nZ, nC, H, W) and `dtype`, and return a
    2-D plane. Whether that plane is a view or a fresh array is the subclass's
    business; `ArrayPlanes` returns a view, so nothing copies.
    """

    @property
    def shape(self) -> tuple[int, int, int, int, int]:
        raise NotImplementedError

    @property
    def dtype(self):
        raise NotImplementedError

    def plane(self, t: int, z: int, c: int) -> np.ndarray:
        """One 2-D plane, all indices **zero-based**.

        Zero-based deliberately, against ij1's one-based positions: this is the
        storage layer, and the one-based convention belongs to the facade above,
        where it is observable. Mixing the two is how off-by-ones get in.
        """
        raise NotImplementedError


class ArrayPlanes(PlaneSource):
    """Planes out of one in-memory array. The default.

    Promotes 2-D and 3-D input to the canonical five axes. The 3-D rule is ij1's
    own: an unlabelled stack is `nSlices=stackSize, nChannels=1, nFrames=1`
    (`ImagePlus.java:1358-1362`), so a bare 3-D array becomes a z-stack rather
    than a time series.
    """

    def __init__(self, arr):
        arr = np.asarray(arr)
        if arr.ndim == 2:
            arr = arr[None, None, None, :, :]
        elif arr.ndim == 3:
            arr = arr[None, :, None, :, :]
        elif arr.ndim != 5:
            raise ValueError(
                "expected a 2-D plane, a 3-D z-stack, or a canonical 5-D "
                f"(nT, nZ, nC, H, W) array; got {arr.ndim} dimensions")
        self._arr = arr

    @property
    def shape(self):
        return self._arr.shape

    @property
    def dtype(self):
        return self._arr.dtype

    @property
    def array(self) -> np.ndarray:
        """The whole 5-D array, for callers that genuinely need it — a
        projection reducing over z, statistics over a stack. Not the way to
        reach one plane."""
        return self._arr

    def plane(self, t, z, c):
        return self._arr[t, z, c]                 # a view; nothing copies


class FilePlanes(PlaneSource):
    """Planes read from disk on demand — ij1's `VirtualStack`.

    `paths` is in canonical order, so index `i` is the plane whose one-based
    stack index is `i + 1`. That is the same ordering `ImagePlus.stack_index`
    produces, which is what lets a folder of single-plane files be addressed
    without a separate index table.

    Nothing is cached. ij1 does not cache either — `VirtualStack.getProcessor`
    re-reads every time — so a slice the user scrolls back to is read again.
    """

    def __init__(self, paths, shape, dtype, read):
        nT, nZ, nC, h, w = shape
        if len(paths) != nT * nZ * nC:
            raise ValueError(f"{len(paths)} paths for {nT * nZ * nC} planes")
        self._paths = tuple(paths)
        self._shape = (nT, nZ, nC, h, w)
        self._dtype = np.dtype(dtype)
        self._read = read

    @property
    def shape(self):
        return self._shape

    @property
    def dtype(self):
        return self._dtype

    @property
    def paths(self):
        return self._paths

    def plane(self, t, z, c):
        nT, nZ, nC, h, w = self._shape
        i = int(np.ravel_multi_index((t, z, c), (nT, nZ, nC)))
        arr = np.asarray(self._read(self._paths[i]))
        if arr.shape != (h, w):
            raise ValueError(f"{self._paths[i]}: expected {(h, w)}, "
                             f"got {arr.shape}")
        return arr


# ---------------------------------------------------------------------------
# ImagePlus
# ---------------------------------------------------------------------------

class ImagePlus:
    """ij1's central image type: planes, dimensions, display range, ROI, title.

    One display range and one LUT **per channel** (`luts`), which is where
    `CompositeImage` puts them (`CompositeImage.java:26`). A plain image is the
    `nC == 1` case of the same store rather than a different arrangement, and
    `composite` decides only whether a set reaches one entry or all of them —
    see `set_display_range`.
    """

    def __init__(self, title, planes, image_type=None, luts=None,
                 calibration=None, composite=False):
        if not isinstance(planes, PlaneSource):
            planes = ArrayPlanes(planes)
        self.planes = planes
        self.title = title
        if image_type is None:
            image_type = type_for_dtype(planes.dtype)
        elif np.dtype(planes.dtype) != np.dtype(DTYPE[image_type]):
            raise ValueError(
                f"image type {image_type} is {np.dtype(DTYPE[image_type])}, "
                f"but the planes are {np.dtype(planes.dtype)}")
        self.image_type = image_type
        nC = planes.shape[2]
        self.luts = list(luts) if luts is not None else [grayscale()
                                                        for _ in range(nC)]
        if len(self.luts) != nC:
            raise ValueError(f"{len(self.luts)} LUTs for {nC} channels")
        self.calibration = calibration if calibration is not None else \
            Calibration(bit_depth=BIT_DEPTH[image_type])
        self.composite = composite
        # ImagePlus.java:99 — `private int[] position = {1,1,1}`, one-based.
        self._position = [1, 1, 1]
        self.roi = None
        # ij1's Overlay (ij/gui/Overlay.java) adds label, font and background
        # properties this does not have; a list of Roi is what both milestones
        # need, and inventing half an Overlay would be worse than saying so.
        self.overlay = None
        self.changes = False        # ImagePlus.java:50 — closing prompts to save
        self._locked = False
        # ImagePlus.java:104 — setDefaultDisplayRange's pair, per image.
        self._default_min = 0.0
        self._default_max = 0.0

    # -- classmethod --------------------------------------------------------
    @classmethod
    def from_array(cls, title, arr, **kw):
        """The common case: a 2-D plane or a 3-D z-stack already in memory."""
        return cls(title, ArrayPlanes(arr), **kw)

    # -- dimensions --------------------------------------------------------
    @property
    def width(self):
        return self.planes.shape[4]

    @property
    def height(self):
        return self.planes.shape[3]

    @property
    def n_channels(self):
        return self.planes.shape[2]

    @property
    def n_slices(self):
        return self.planes.shape[1]

    @property
    def n_frames(self):
        return self.planes.shape[0]

    def dimensions(self):
        """ImagePlus.getDimensions, ImagePlus.java:1339-1349 — (w, h, nC, nZ, nT).

        ij1 calls `verifyDimensions()` first, which *repairs* the fields when
        they contradict the stack size. There is nothing to repair here: the
        shape is the source's own, so the invariant holds by construction rather
        than by correction. That absence is the point of ADR 0007.
        """
        return (self.width, self.height,
                self.n_channels, self.n_slices, self.n_frames)

    def stack_size(self):
        """ImagePlus.getStackSize — nC * nZ * nT."""
        return self.n_channels * self.n_slices * self.n_frames

    def n_dimensions(self):
        """ImagePlus.getNDimensions, ImagePlus.java:1301-1308 — 2 to 5.

        Counts only axes longer than 1, so a 5-D array of shape (1, 17, 1, h, w)
        is three-dimensional.
        """
        return 2 + sum(1 for n in (self.n_channels, self.n_slices,
                                   self.n_frames) if n > 1)

    def is_hyperstack(self):
        """ImagePlus.isHyperStack, ImagePlus.java:1296-1298."""
        return self.n_dimensions() > 3

    # -- the index arithmetic ----------------------------------------------
    def stack_index(self, c, z, t):
        """ImagePlus.getStackIndex, ImagePlus.java:1916-1924 — one-based.

        ij1 writes the arithmetic out:

            return (frame-1)*nChannels*nSlices + (slice-1)*nChannels + channel;

        which is precisely the C-order flat index into (nT, nZ, nC), plus one.
        So it is derived here rather than copied, and `tests/test_image_plus.py`
        asserts the two agree across a sweep of shapes.

        The **clamping is transcribed**, because it is observable: ij1 silently
        pulls each coordinate into range rather than raising
        (`ImagePlus.java:1917-1922`), so `stack_index(99, 1, 1)` on a
        single-channel image is the first plane and not an error.
        """
        c = min(max(c, 1), self.n_channels)
        z = min(max(z, 1), self.n_slices)
        t = min(max(t, 1), self.n_frames)
        flat = np.ravel_multi_index(
            (t - 1, z - 1, c - 1),
            (self.n_frames, self.n_slices, self.n_channels))
        return int(flat) + 1

    def position_from_index(self, n):
        """ImagePlus.convertIndexToPosition, ImagePlus.java:1948-1957 — (c, z, t).

        The inverse, and ij1 *raises* here rather than clamping (`:1949-1950`) —
        the asymmetry with `getStackIndex` is ij1's, not a slip.
        """
        if n < 1 or n > self.stack_size():
            raise ValueError(f"n out of range: {n}")
        t, z, c = np.unravel_index(
            n - 1, (self.n_frames, self.n_slices, self.n_channels))
        return int(c) + 1, int(z) + 1, int(t) + 1

    # -- position ----------------------------------------------------------
    @property
    def position(self):
        """(c, z, t), one-based — ij1's `position` field, ImagePlus.java:99."""
        return tuple(self._position)

    def set_position(self, c, z, t):
        """ImagePlus.setPosition, ImagePlus.java:1850. Clamps, as ij1 does."""
        self._position = [min(max(c, 1), self.n_channels),
                          min(max(z, 1), self.n_slices),
                          min(max(t, 1), self.n_frames)]

    def set_slice(self, n):
        """ImagePlus.setSlice, ImagePlus.java:1966 — position from a flat index.

        **The display range survives**, which is not obvious from ij1's storage:
        `setSlice` swaps the pixel array into the *existing* processor
        (`ip.setPixels(pixels)`) rather than building a new one, so the
        processor's min/max carry over. Here it survives because the range never
        lived on the plane in the first place.
        """
        self.set_position(*self.position_from_index(n))

    @property
    def current_slice(self):
        """ImagePlus.getCurrentSlice — the one-based flat index of `position`."""
        return self.stack_index(*self.position)

    # -- pixels ------------------------------------------------------------
    def plane(self, c=None, z=None, t=None):
        """The 2-D plane at (c, z, t), defaulting to the current position.

        Stands in for `ImagePlus.getProcessor` — see the module docstring on why
        there is no processor object. A view when the planes are in memory.
        """
        pc, pz, pt = self.position
        c, z, t = (c or pc), (z or pz), (t or pt)
        c = min(max(c, 1), self.n_channels)
        z = min(max(z, 1), self.n_slices)
        t = min(max(t, 1), self.n_frames)
        return self.planes.plane(t - 1, z - 1, c - 1)

    def bit_depth(self):
        """ImagePlus.getBitDepth, ImagePlus.java:1376-1396. 24 for RGB, not 32."""
        return BIT_DEPTH[self.image_type]

    # -- display range -----------------------------------------------------
    @property
    def lut(self):
        """The current channel's LUT, and so its display range."""
        return self.luts[self.position[0] - 1]

    def display_range(self):
        """ImagePlus.getDisplayRangeMin/Max, ImagePlus.java:3126-3134.

        Falls back to the data when unset, as `ShortProcessor.getMin` does
        (`:248-256`: `if (!minMaxSet) findMinAndMax()`). Note *which* data: ij1
        walks the **current plane only**, not the whole stack, because
        `findMinAndMax` runs on one processor's `pixels`.
        """
        lut = self.lut
        if lut.is_set:
            return lut.min, lut.max
        p = self.plane()
        return float(p.min()), float(p.max())

    def set_display_range(self, lo, hi):
        """ImagePlus.setDisplayRange, ImagePlus.java:3117-3120.

        **`(0, 0)` means reset**, not an empty range — `ShortProcessor`
        intercepts it before storing (`:268-271`). That sentinel is behaviour, so
        it is reproduced even though `Lut.min is None` would express "unset"
        directly.

        The **broadcast** is the ADR 0007 decision made visible: ij1 stores one
        range on one processor and swaps pixel arrays through it, so for a
        non-composite image a single range covers every slice, channels included.
        Only `CompositeImage` makes it per-channel (`CompositeImage.java:26`), so
        `composite` decides whether this reaches one LUT or all of them.
        """
        if lo == 0 and hi == 0:
            self.reset_display_range()
            return
        targets = ([self.position[0] - 1] if self.composite
                   else range(self.n_channels))
        for i in targets:
            self.luts[i].min = float(lo)
            self.luts[i].max = float(hi)

    def set_default_display_range(self, lo, hi):
        """ImagePlus.setDefaultDisplayRange, ImagePlus.java:3166-3169."""
        self._default_min, self._default_max = float(lo), float(hi)

    def reset_display_range(self):
        """ImagePlus.resetDisplayRange, ImagePlus.java:3157-3164.

        Three-way, in this order:

            if (defaultMin!=0.0 || defaultMax!=0.0)
                setDisplayRange(defaultMin, defaultMax);
            else if (imageType==GRAY16 && default16bitDisplayRange>=8
                     && default16bitDisplayRange<=16
                     && !(getCalibration().isSigned16Bit()))
                ip.setMinAndMax(0, Math.pow(2,default16bitDisplayRange)-1);
            else
                ip.resetMinAndMax();

        The middle branch is `Edit > Options > Appearance`'s "16-bit range",
        which is **session-scoped** — `ContrastAdjuster.set16bitRange` writes no
        preference at all (see `prefs.DEFAULT_16BIT_RANGE`). It defaults to 0, so
        the ordinary path is the third: the full data range.

        And the third branch is `resetMinAndMax` — the plane's **true min and
        max**, which is *not* `contrast_adjuster.auto_range`. Auto's histogram
        walk is what the B&C window's Auto button does; opening an image does
        this. Two different numbers, and conflating them changes what a 16->8-bit
        conversion exports.
        """
        if self._default_min != 0.0 or self._default_max != 0.0:
            self.set_display_range(self._default_min, self._default_max)
            return
        r = prefs.get(prefs.DEFAULT_16BIT_RANGE)
        if (self.image_type == GRAY16 and 8 <= r <= 16
                and not self.calibration.is_signed_16bit()):
            self.set_display_range(0, 2 ** r - 1)
            return
        p = self.plane()
        lo, hi = float(p.min()), float(p.max())
        targets = ([self.position[0] - 1] if self.composite
                   else range(self.n_channels))
        for i in targets:
            self.luts[i].min, self.luts[i].max = lo, hi

    # -- lock --------------------------------------------------------------
    @property
    def locked(self):
        return self._locked

    def lock(self):
        """ImagePlus.lock — False if it was already locked, which is how
        `Converter.run` decides to log `<<Converter: image is locked>>` and give
        up rather than convert."""
        if self._locked:
            return False
        self._locked = True
        return True

    def unlock(self):
        self._locked = False

    # -- title -------------------------------------------------------------
    def window_title(self, mag=1.0):
        return title_bar(self.title, mag)

    def __repr__(self):
        w, h, nC, nZ, nT = self.dimensions()
        return (f"<ImagePlus {self.title!r} {w}x{h} "
                f"c={nC} z={nZ} t={nT} {self.bit_depth()}-bit>")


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
