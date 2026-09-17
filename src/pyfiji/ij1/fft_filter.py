"""TRANSCRIPTION — ij/plugin/filter/FFTFilter.java, `tileMirror` and nothing else of it.

**This module declares no row and answers no click.** `ij.plugin.filter.FFTFilter` backs
`Process ▸ FFT ▸ Bandpass Filter...`, which is
[#414](https://github.com/aseeber/PyFiji/issues/414)'s row and not
[#352](https://github.com/aseeber/PyFiji/issues/352)'s. What #352 needed from this file is
one public method: `FFTCustomFilter.newFHT:101` and `:104` call
`new FFTFilter().tileMirror(...)` to build the padded, mirrored square the transform runs
on, and a `Custom Filter...` that could not pad could not run.

So the file exists at the size of its one caller, with no `MENU_ROWS` and no `MENU_GAPS` —
`executer._register_module` reads a module with neither as one that registers nothing, which
is `ij1/compiler.py`'s arrangement read the other way round (that one is gaps and no rows).
`Bandpass Filter...` therefore still classifies as `NotBuilt` against
`ij.plugin.filter.FFTFilter`, which is what its own ticket is for.

**Why a partial transcription is the right unit here and not a smell.** ADR 0018's rule is
that a *row* must answer; a *class* is free to arrive in the pieces its callers need, and
`ij1/binary_processor.py` landed the same way (two of `BinaryProcessor`'s methods, because
`Outline` and `Skeletonize` were the two rows asking). The alternative — transcribing
`FFTFilter.run`, `filterLargeSmall`, `showDialog` and `setup` here — would be building
#414's row inside #352's commit, which is the thing the one-ticket rule exists to stop.
What is left undone is named at the bottom of this file rather than left to a reader's
inference.

WHAT `tileMirror` IS FOR, AND WHY IT IS NOT A PAD
=================================================

A Fourier transform treats its input as periodic, so an image whose left edge does not
continue smoothly into its right edge transforms with a hard discontinuity — a cross of
energy through the origin of the spectrum. Padding with a constant does not fix that; it
moves the discontinuity to the pad's boundary. Mirroring does: the tiled plane is even about
every edge of the original, so the periodic continuation is continuous.

The method tiles the whole output with reflected copies, four loops that between them cover
the four parities of `(i, j)`, and the flips before and between the loops are what put the
right reflection in each tile. `i1`/`j1` count how many tiles fit to the left of and above
the insertion point and `i2`/`j2` how many fit to its right and below — as `ceil` over a
`double`, so a partial tile still counts as one.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import image_processor
from pyfiji.ij1.ij import IJ


class FFTFilter:
    """`ij.plugin.filter.FFTFilter`, of which only `tileMirror` is here. See the header."""

    def tile_mirror(self, ip, width: int, height: int, x: int, y: int):
        """`tileMirror(ImageProcessor,int,int,int,int)`, FFTFilter.java:159-211.

        ij1's own comment: *"Puts ImageProcessor (ROI) into a new ImageProcessor of size
        width x height y at position (x,y). The image is mirrored around its edges to avoid
        wrap around effects of the FFT."*

        **`(i1%2) > 0.5` is an integer remainder compared against a double** (`:179`,
        `:181`), which is ij1 writing `i1` odd the long way; `i1` is non-negative here, so
        `i1 % 2` is 0 or 1 and the test is `== 1`. Transcribed as ij1 spells it, because a
        reader who simplifies it to `i1 & 1` has to satisfy themselves about the sign first
        and this is where that argument lives.

        **The four loops are one loop over the four parities of `(i, j)`**, and the flips
        between them are cumulative rather than absolute: `ip2` is flipped horizontally
        before the second group, vertically before the third, and horizontally again before
        the fourth — so the fourth group sees a vertically-flipped-only copy, which is the
        reflection an odd `j` with an even `i` needs. Writing them as one loop with a
        computed reflection would be a different program with the same output, and the
        flips-as-state form is what the citations point at.

        **`IJ.error` here takes one argument** (`:163`), which is the overload that aborts
        the macro itself off any thread not named `...JavaScript` — `ij.py`'s `error` and
        #351's reading. So a caller that hands this method an out-of-bounds origin does not
        get the `None` the signature promises; it gets a cancelled macro. Both halves are
        transcribed and `tests/test_fft_invariant_rows.py` §7 drives the guard.

        `IJ.debugMode`'s log line at `:161` is omitted: PyFiji has no `IJ.debugMode`, the
        line writes nothing anywhere else reads, and inventing the flag to keep a log
        statement would be a preference nothing sets.
        """
        if x < 0 or x > (width - 1) or y < 0 or y > (height - 1):   # :162
            IJ.error("Image to be tiled is out of bounds.")          # :163
            return None                                              # :164
        ipout = ip.create_processor(width, height)                   # :167
        ip2 = image_processor.crop(ip)                               # :169
        w2 = ip2.width                                               # :170
        h2 = ip2.height                                              # :171
        i1 = int(math.ceil(x / float(w2)))                           # :175
        i2 = int(math.ceil((width - x) / float(w2)))                 # :176
        j1 = int(math.ceil(y / float(h2)))                           # :177
        j2 = int(math.ceil((height - y) / float(h2)))                # :178
        if (i1 % 2) > 0.5:                                           # :180-181
            image_processor.flip_horizontal(ip2)
        if (j1 % 2) > 0.5:                                           # :182-183
            image_processor.flip_vertical(ip2)
        for i in range(-i1, i2, 2):                                  # :185-189
            for j in range(-j1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        image_processor.flip_horizontal(ip2)                         # :191
        for i in range(-i1 + 1, i2, 2):                              # :192-196
            for j in range(-j1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        image_processor.flip_vertical(ip2)                           # :198
        for i in range(-i1 + 1, i2, 2):                              # :199-203
            for j in range(-j1 + 1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        image_processor.flip_horizontal(ip2)                         # :205
        for i in range(-i1, i2, 2):                                  # :206-210
            for j in range(-j1 + 1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        return ipout                                                 # :212


#: What this file does **not** have, named rather than inferred: `setup`, `run`,
#: `showDialog`, `filterLargeSmall`, `setSignedDouble`, `makeFilter` and the eight statics
#: behind the *Bandpass Filter...* dialog. They are
#: [#414](https://github.com/aseeber/PyFiji/issues/414)'s, and that row's bucket is still
#: `NotBuilt` against `ij.plugin.filter.FFTFilter` — which it should be, because nothing
#: here answers it. A module with no `MENU_ROWS` and no `MENU_GAPS` registers nothing
#: (`executer._register_module`), so this file cannot change that classification by
#: existing.
NOT_TRANSCRIBED_HERE = (
    "setup", "run", "showDialog", "filterLargeSmall", "setSignedDouble", "makeFilter")
