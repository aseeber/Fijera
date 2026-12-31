"""TRANSCRIPTION — ij/process/BinaryProcessor.java, whole.

Two of `Process ▸ Binary`'s nine rows — `Outline` and `Skeletonize` — are a single
delegation each from `ByteProcessor` into this class. Findings:
`docs/wayfinder/binary-rows.md` ([#412](https://github.com/aseeber/PyFiji/issues/412)).

A SUBCLASS THAT SHARES ITS PARENT'S PIXELS AND ASKS THE PARENT ANYWAY
=====================================================================

`BinaryProcessor(ByteProcessor ip)` (`:13-17`) calls
`super(ip.getWidth(), ip.getHeight(), (byte[])ip.getPixels(), ip.getColorModel())` — the
**same array**, not a copy — copies the roi, and then keeps a `parent` reference besides.
So the child is a second view of one image, and the two questions it puts to `parent`
(`isInvertedLut` at `:24`, `getPixelsCopy` at `:27`) would have the same answers asked of
itself. The indirection is belt and braces in ij1 and has nowhere to land here at all: ADR
0007 makes a `Plane` a value, so there is no object identity to share and no parent to ask.
Both modules below therefore take what ij1 reads off `parent` as a parameter, which is the
same move `image_processor.set_roi` made for the roi.

**The one place the parent reference is not redundant is `getPixelsCopy`.** `Binary.run:122`
sets `setSnapshotCopyMode(true)` on the *parent*, and `process` reads the copy through
`parent` — so `Outline` consumes that one-shot flag and `Skeletonize` does not, because
`skeletonize` builds a fresh `BinaryProcessor` whose own flag is false and `thin` asks
*itself* for the copy (`:205`). See `byte_processor.filter_` for why the flag is
unobservable either way.

WHAT `process` DOES NOT TOUCH
=============================

`process` (`:21-61`) loops `yMin..yMax` and `xMin..xMax` and has **no `filterEdge`** — where
`ByteProcessor.filter` follows its interior loop with four border passes (`:678-681`), this
one simply stops. So `Outline` leaves the image's one-pixel border exactly as it found it,
and an object touching the edge keeps a solid edge run rather than being outlined along it.
That is a real behavioural difference between two methods that otherwise share a loop
skeleton, and it is ij1's, not a gap here.

`process` also takes a `count` argument (`:21`) that no arm reads and that its one caller
passes as `0` (`:253`). Absent here for `edm.EDM.__init__`'s reason.
"""
from __future__ import annotations

import os

import numpy as np

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

#: `:19` — `static final int OUTLINE=0`. The only member of a switch with one case; ij1
#: kept the shape of `ByteProcessor.filter`'s dispatch without keeping its arms.
OUTLINE = 0

#: `:65-74`, the 256-entry thinning table, with ij1's own two patch comments above it:
#: *"2012/09/16: 3,0 1->0"* and *"2012/09/16: 24,0 2->0"* — the row/column coordinates of
#: the two entries those dates changed, in the 32-per-row layout reproduced here.
#:
#: `:94-102` states the semantics: an entry of **1** means delete this pixel on the first
#: pass, **2** on the second, **3** on either. Pixels come off the right and bottom edges of
#: an object on an even pass and off the left and top on an odd one, which is what makes the
#: result symmetric; a table applied on one parity only would shave objects to one side.
#:
#: Extracted from the Java rather than retyped — 512 digits across two tables is not
#: something a reader can proof-read, and `tests/test_binary_rows.py` §5 re-extracts both
#: from `build/ij1src` and asserts equality, so the transcription has an oracle rather than
#: a claim. 103 is the sum of this one and 19 of the other, which is the cheap check a
#: reader can do by eye against that test.
TABLE = (
    0, 0, 0, 0, 0, 0, 1, 3, 0, 0, 3, 1, 1, 0, 1, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 3, 0, 3, 3,
    0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 3, 0, 2, 2,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    2, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 2, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 3, 0, 2, 0,
    0, 0, 3, 1, 0, 0, 1, 3, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1,
    3, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    2, 3, 1, 3, 0, 0, 1, 3, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    2, 3, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3, 0, 1, 0, 0, 0, 0, 2, 2, 0, 0, 2, 0, 0, 0,
)

#: `:78-87`, the **second** table, *"to remove 'stuck' pixels"* (`:143`), with its own patch
#: comments *"2013/12/02: 16,6 2->0"* and *"2013/12/02: 24,5 0->2"*.
#:
#: **A skeletonize that stops after the first table is not this algorithm.** `skeletonize2`
#: runs `TABLE` to exhaustion and then runs this one to exhaustion (`:143-150`), and only 19
#: of its 256 entries are nonzero against `TABLE`'s far denser 103 — it is a mopping-up pass
#: over configurations the first table's rules leave standing. The easiest way to port this
#: class wrongly is to notice one table and not the second.
TABLE2 = (
    0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 2, 2, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
)

#: `thin`'s bit weights, `:225-232`, in the order ij1 assigns them:
#:
#:     p1 -> 1     p2 -> 2     p3 -> 4
#:     p4 -> 128               p6 -> 8
#:     p7 -> 64    p8 -> 32    p9 -> 16
#:
#: **A clockwise walk from the top-left, not raster order.** Raster order would give `p4`
#: the weight 8 and `p6` the weight 16, so a table written for one indexing and read with
#: the other is not a subtly different skeleton — it is a different function of the
#: neighbourhood at 254 of the 256 entries. Held as a table here so that the pairing is one
#: fact a reader can check against the Java, rather than eight lines of `|=`.
INDEX_WEIGHTS = ((0, 1), (1, 2), (2, 4), (5, 8), (8, 16), (7, 32), (6, 64), (3, 128))

_TABLE_ARR = np.asarray(TABLE, dtype=np.uint8)
_TABLE2_ARR = np.asarray(TABLE2, dtype=np.uint8)
_TABLE_LUTS = (
    (_TABLE_ARR == 1) | (_TABLE_ARR == 3),
    (_TABLE_ARR == 2) | (_TABLE_ARR == 3),
)
_TABLE2_LUTS = (
    (_TABLE2_ARR == 1) | (_TABLE2_ARR == 3),
    (_TABLE2_ARR == 2) | (_TABLE2_ARR == 3),
)
_THIN_STRIP_ROWS = 64


def _thin_lut(table, pass_):
    """Return the 256-entry bool deletion LUT for `(table, pass_ & 1)`."""
    if table is TABLE:
        return _TABLE_LUTS[pass_ & 1]
    if table is TABLE2:
        return _TABLE2_LUTS[pass_ & 1]
    t_arr = np.asarray(table, dtype=np.int16)
    if pass_ & 1:
        return (t_arr == 2) | (t_arr == 3)
    return (t_arr == 1) | (t_arr == 3)


def _thin_dense_pass(fg, fg_u8, out, bg, lut, idx_buf, del_buf):
    """Apply one synchronous thinning pass over `fg`/`fg_u8` in L2-hot strips.

    Reads only from `fg`/`fg_u8` and writes deleted pixels to `out` (and marks them in a
    deferred list or separate pass on `fg` by caller), returning `(removed_count, del_strips)`.
    """
    height, _width = out.shape
    y_end = height - 1
    total = 0
    strips = []
    for y0 in range(1, y_end, _THIN_STRIP_ROWS):
        y1 = min(y0 + _THIN_STRIP_ROWS, y_end)
        fg_strip = fg[y0:y1, 1:-1]
        if not fg_strip.any():
            continue
        rows = y1 - y0
        idx = idx_buf[:rows]
        del_mask = del_buf[:rows]
        # Pack 8-neighbour bits MSB->LSB (p4=128, p7=64, p8=32, p9=16, p6=8, p3=4, p2=2, p1=1).
        np.copyto(idx, fg_u8[y0:y1, :-2])
        idx <<= 1
        idx |= fg_u8[y0 + 1:y1 + 1, :-2]
        idx <<= 1
        idx |= fg_u8[y0 + 1:y1 + 1, 1:-1]
        idx <<= 1
        idx |= fg_u8[y0 + 1:y1 + 1, 2:]
        idx <<= 1
        idx |= fg_u8[y0:y1, 2:]
        idx <<= 1
        idx |= fg_u8[y0 - 1:y1 - 1, 2:]
        idx <<= 1
        idx |= fg_u8[y0 - 1:y1 - 1, 1:-1]
        idx <<= 1
        idx |= fg_u8[y0 - 1:y1 - 1, :-2]
        np.take(lut, idx, out=del_mask)
        del_mask &= fg_strip
        cnt = int(np.count_nonzero(del_mask))
        if cnt:
            out[y0:y1, 1:-1][del_mask] = bg
            strips.append((y0, y1, np.array(del_mask, copy=True)))
            total += cnt
    return total, strips


def _window(src, x_min, x_max, y_min, y_max):
    """The nine shifted views of one array that ij1's sliding `p1..p9` walk produces.

    ij1 carries six of the nine across each step of `x` and reads three fresh ones
    (`:40-45`, `:216-223`); the window is the same 3x3 either way. In raster order, so
    `win[4]` is the centre and `INDEX_WEIGHTS` is what maps the rest onto ij1's own bits.
    """
    return [src[y_min - 1 + dy:y_max + dy, x_min - 1 + dx:x_max + dx]
            for dy in (0, 1, 2) for dx in (0, 1, 2)]


def process(pixels, bg_color, roi=None):
    """`process(int type, int count)`, :21-61 — with `type` fixed at `OUTLINE`.

    ij1's switch has one case and its `count` argument has no reader; both are collapsed
    here, and the module docstring says why.

    **The rule, `:48-55`: a foreground pixel with no background neighbour becomes
    background.** So what survives is exactly the set of foreground pixels that touch the
    background 8-connectedly — the object's boundary — and the interior is erased. It is
    not an edge detector and not a morphological gradient: a one-pixel-wide line is
    entirely boundary and comes through untouched.

    `bg_color` is `parent.isInvertedLut() ? 0 : 255` (`:23-25`), taken as a parameter for
    the module docstring's reason. Note that it is the *LUT* that decides it and not
    `Prefs.blackBackground` — `Binary.outline:163-167` is what brings the preference in, by
    inverting the pixels either side of this call rather than by changing this value.
    """
    src = np.array(pixels, dtype=np.uint8, copy=True)          # :27, getPixelsCopy
    out = np.array(pixels, dtype=np.uint8, copy=True)
    from pyfiji.ij1 import byte_processor

    x_min, x_max, y_min, y_max = byte_processor._roi_bounds(out, roi)
    if x_max < x_min or y_max < y_min:
        return out
    win = _window(src, x_min, x_max, y_min, y_max)
    centre = win[4]                                            # :49, `v = p5`
    has_bg_neighbour = np.zeros(centre.shape, dtype=bool)
    for i in (0, 1, 2, 3, 5, 6, 7, 8):                         # :51-52
        has_bg_neighbour |= (win[i] == bg_color)
    # `:50`'s `if (v!=bgColor)` and `:53`'s assignment: a background centre is copied
    # through untouched, and a foreground one survives only if a neighbour is background.
    interior = (centre != bg_color) & ~has_bg_neighbour
    out[y_min:y_max + 1, x_min:x_max + 1] = np.where(interior, bg_color, centre)
    return out


def outline(pixels, inverted_lut, roi=None):
    """`outline()`, :252-254 — `process(OUTLINE, 0)`."""
    return process(pixels, 0 if inverted_lut else 255, roi)    # :23-25


def thin(pixels, pass_, table, foreground):
    """`thin(int pass, int[] table)`, :202-250 — one pass, and the count it removed.

    Returns `(pixels, removed)`; ij1 writes in place and returns the count alone.

    **`bgColor` is `-1` and not `255`, and that is the detail that breaks a port**
    (`:203`). `p5 = pixels2[offset]` at `:213` has **no `&0xff`**, unlike every other read
    in this class and in `ByteProcessor.filter`, so the whole method compares *signed*
    bytes: a background of 255 arrives as -1, and `(byte)v` on the way out turns -1 back
    into 255. In `uint8` the two spellings coincide at `255 - foreground`, which is what
    this transcription uses — the signedness is a Java storage fact with no consequence
    here, and saying so is cheaper than carrying an `int8` view through the method.

    **The parity decides which half of the table applies** (`:234-244`): an odd pass deletes
    codes 2 and 3, an even pass codes 1 and 3. `skeletonize2` always calls this in pairs, so
    the two halves alternate and neither ever runs alone.

    The loop is `yMin..yMax`/`xMin..xMax` after `skeletonize2`'s `resetRoi`, i.e. the
    interior — and `skeletonize2` has already painted the border background, so no border
    pixel is a deletion candidate and none is ever read as a foreground neighbour.
    """
    bg = 255 - foreground
    if (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and 0 <= bg <= 255
    ):
        src = np.ascontiguousarray(pixels, dtype=np.uint8)
        height, width = src.shape
        out = np.empty_like(src)
        if height < 3 or width < 3:
            np.copyto(out, src)
            return out, 0
        lut = np.ascontiguousarray(_thin_lut(table, pass_), dtype=np.uint8)
        removed = int(_fijera_accel.binary_thin_pass(src, out, lut, int(bg)))
        return out, removed
    out = np.array(pixels, dtype=np.uint8, copy=True, order="C")  # :205
    height, width = out.shape
    if height < 3 or width < 3:
        return out, 0
    bg = 255 - foreground                                      # :203, as a uint8
    fg = out != bg
    if not fg[1:-1, 1:-1].any():
        return out, 0
    fg_u8 = fg.view(np.uint8)
    lut = _thin_lut(table, pass_)                              # :233-244
    strip_h = min(_THIN_STRIP_ROWS, height - 2)
    idx_buf = np.empty((strip_h, width - 2), dtype=np.uint8)
    del_buf = np.empty((strip_h, width - 2), dtype=bool)
    removed, _ = _thin_dense_pass(fg, fg_u8, out, bg, lut, idx_buf, del_buf)
    return out, removed                                        # :249


def _has_edge_pixels(pixels, foreground):
    """`hasEdgePixels`, :154-175 — is any object touching the border?

    ij1 walks all four borders and never short-circuits: the loops have no `break` and the
    flag is only ever set true, so a foreground pixel in the top-left corner still costs
    the other three walks. Kept as four whole-border tests rather than one `any` over a
    ring, because the *cost* is not the point and the shape is.
    """
    return bool((pixels[0, :] == foreground).any()             # :158-161
                or (pixels[-1, :] == foreground).any()         # :162-165
                or (pixels[:, 0] == foreground).any()          # :166-169
                or (pixels[:, -1] == foreground).any())        # :170-173


def _expand(pixels, foreground):
    """`expand`, :177-190 — one pixel of background on every side, when it is needed.

    `createProcessor(w+2, h+2)` gives zeros (`ByteProcessor.java:136-143`); when the
    foreground is 0 those zeros are *objects*, so ij1 fills the new plane with 255 first
    (`:181-184`) and only then inserts. Either way the new ring is background, which is what
    `skeletonize2`'s border painting would otherwise have to eat into the real image to
    achieve — and that is the whole purpose: without the pad, an object touching the edge
    would be cut by the background border `skeletonize2` draws before it is thinned.
    """
    height, width = pixels.shape
    fill = 255 if foreground == 0 else 0                       # :179-184
    out = np.full((height + 2, width + 2), fill, dtype=np.uint8)
    out[1:height + 1, 1:width + 1] = pixels                    # :185, insert(this, 1, 1)
    return out


def skeletonize(pixels, foreground):
    """`skeletonize(int foreground)`, :104-112 — the guard, the pad, the thinning.

    `:105-106` rejects anything but 0 or 255 with an `IllegalArgumentException`, which is
    `ValueError` here; `Binary.skeletonize:176-179` derives its argument from
    `Prefs.blackBackground` and the LUT and so can only ever pass one of the two.

    The three statements after it are the pad/thin/unpad bracket of `_expand`,
    `_skeletonize2` and `shrink` (`:108-111`), and the *same* `edgePixels` decides both
    ends — so an image with no object on its border is thinned in place and never copied.
    """
    if foreground not in (255, 0):                             # :105-106
        raise ValueError("Skeletonize: foreground must be 255 or 0")
    edge_pixels = _has_edge_pixels(pixels, foreground)         # :108
    working = _expand(pixels, foreground) if edge_pixels else np.array(   # :109
        pixels, dtype=np.uint8, copy=True)
    working = _skeletonize2(working, foreground)               # :110
    if edge_pixels:                                            # :111, shrink, :192-200
        return np.array(working[1:-1, 1:-1], dtype=np.uint8, copy=True)
    return working


def _skeletonize2(pixels, foreground):
    """`skeletonize2`, :120-152 — the border, then two tables run to exhaustion.

    **The four `lineTo` calls at `:127-130` paint the whole border background**, and the
    fourth is written `lineTo(width/*-1*/, height-1)` — ij1 commented the `-1` out rather
    than deleting it. The extra column is off the array and `drawPixel` clips it
    (`ByteProcessor.java:384-387`), so the two spellings draw the same row; the comment is
    what says the author knew.

    **Two `do/while` loops, not one** (`:135-142`, `:143-150`), each running *pairs* of
    passes until a pair removes nothing. The pairing is why the parity in `thin` alternates
    and the pass counter is shared across both loops — so the second table's first pass
    inherits whatever parity the first loop left, and `pass` is not reset between them.

    The four `snapshot()` calls (`:136`, `:139`, `:144`, `:147`) have **no reader on this
    path** and are not transcribed. `thin` takes its copy through `getPixelsCopy` on *this*
    object, whose `snapshotCopyMode` is false — `BinaryProcessor`'s constructor does not
    carry the parent's flag and nothing here sets it — so the copy is always a real copy and
    the snapshot buffer is written and never read. `IJ.debugMode`'s *"Skel Movie"* stack
    (`:131-134`, `:138`, `:141`, `:146`, `:149`, `:151`) is absent for the same reason one
    step further out: PyFiji has no `IJ.debugMode`.
    """
    out = np.array(pixels, dtype=np.uint8, copy=True, order="C")
    background = 255 - foreground                              # :125
    out[:, 0] = background                                     # :127
    out[0, :] = background                                     # :128
    out[:, -1] = background                                    # :129
    out[-1, :] = background                                    # :130
    height, width = out.shape
    if height < 3 or width < 3:
        return out
    if (
        _fijera_accel is not None
        and os.environ.get("FIJERA_NO_ACCEL") != "1"
        and 0 <= background <= 255
    ):
        _fijera_accel.binary_skeletonize_loop(
            out, int(background),
            _TABLE_LUTS[0], _TABLE_LUTS[1],
            _TABLE2_LUTS[0], _TABLE2_LUTS[1],
        )
        return out
    fg = out != background
    fg_u8 = fg.view(np.uint8)
    interior_size = (height - 2) * (width - 2)
    n_fg = int(np.count_nonzero(fg[1:-1, 1:-1]))
    if n_fg == 0:
        return out
    strip_h = min(_THIN_STRIP_ROWS, height - 2)
    idx_buf = np.empty((strip_h, width - 2), dtype=np.uint8)
    del_buf = np.empty((strip_h, width - 2), dtype=bool)
    ry = None
    rx = None
    # Switch from dense L2-tiled sweeps to tracked active coordinates once fg is sparse.
    sparse_thresh = max(4096, interior_size // 5)

    def _run_pass(luts, p):
        nonlocal n_fg, ry, rx
        lut = luts[p & 1]
        if n_fg == 0:
            return 0
        if ry is None and n_fg <= sparse_thresh:
            iy, ix = np.nonzero(fg[1:-1, 1:-1])
            ry = iy + 1
            rx = ix + 1
        if ry is not None:
            if ry.size == 0:
                return 0
            idx = np.array(fg_u8[ry, rx - 1], copy=True)
            idx <<= 1
            idx |= fg_u8[ry + 1, rx - 1]
            idx <<= 1
            idx |= fg_u8[ry + 1, rx]
            idx <<= 1
            idx |= fg_u8[ry + 1, rx + 1]
            idx <<= 1
            idx |= fg_u8[ry, rx + 1]
            idx <<= 1
            idx |= fg_u8[ry - 1, rx + 1]
            idx <<= 1
            idx |= fg_u8[ry - 1, rx]
            idx <<= 1
            idx |= fg_u8[ry - 1, rx - 1]
            rem = lut[idx]
            cnt = int(np.count_nonzero(rem))
            if cnt:
                del_y = ry[rem]
                del_x = rx[rem]
                fg[del_y, del_x] = False
                out[del_y, del_x] = background
                keep = ~rem
                ry = ry[keep]
                rx = rx[keep]
                n_fg -= cnt
            return cnt
        cnt, strips = _thin_dense_pass(fg, fg_u8, out, background, lut, idx_buf, del_buf)
        if cnt:
            for y0, y1, mask in strips:
                fg[y0:y1, 1:-1][mask] = False
            n_fg -= cnt
        return cnt

    pass_ = 0                                                  # :122
    while True:                                                # :135-142
        removed = _run_pass(_TABLE_LUTS, pass_)
        pass_ += 1
        more = _run_pass(_TABLE_LUTS, pass_)
        pass_ += 1
        if removed + more <= 0:
            break
    while True:                                                # :143-150
        removed = _run_pass(_TABLE2_LUTS, pass_)
        pass_ += 1
        more = _run_pass(_TABLE2_LUTS, pass_)
        pass_ += 1
        if removed + more <= 0:
            break
    return out
