"""TRANSCRIPTION — ij/process/BinaryInterpolator.java, signed integer distance transform
and binary slice interpolation.

Takes a binary stack (or an image + per-slice ROIs) where some slices contain foreground
regions and others are empty, and interpolates the unlabeled slices by weighting the
signed integer distance transform (3-4 chamfer metric) of the bounding labeled slices.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (
    blitter,
    byte_processor,
    image_plus,
    roi as roi_module,
    threshold_to_selection,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.image_stack import Stack


class IDT:
    """`BinaryInterpolator.IDT`, BinaryInterpolator.java:119-185 — signed integer distance
    transform using 3 (orthogonal) and 4 (diagonal) chamfer weights.
    """

    def __init__(self, w: int, h: int):
        """`IDT()`, BinaryInterpolator.java:122-128."""
        self.w = w
        self.h = h
        self.infinity = (w + h) * 9                                       # :124
        self.result = np.full((h, w), self.infinity, dtype=np.int64)      # :123-127

    def init(self, pixels: np.ndarray) -> int:
        """`init(byte[])`, BinaryInterpolator.java:130-143."""
        nz = np.asarray(pixels) != 0
        pad_f = np.pad(nz, 1, constant_values=False)
        h, w = self.h, self.w
        all_nz_nbrs = (
            pad_f[0:h, 0:w] & pad_f[0:h, 1:w + 1] & pad_f[0:h, 2:w + 2]
            & pad_f[1:h + 1, 0:w] & pad_f[1:h + 1, 2:w + 2]
            & pad_f[2:h + 2, 0:w] & pad_f[2:h + 2, 1:w + 1] & pad_f[2:h + 2, 2:w + 2]
        )
        boundary = nz & ~all_nz_nbrs                                      # :136
        count = int(boundary.sum())                                       # :138
        any_nz_nbr = (
            pad_f[0:h, 0:w] | pad_f[0:h, 1:w + 1] | pad_f[0:h, 2:w + 2]
            | pad_f[1:h + 1, 0:w] | pad_f[1:h + 1, 2:w + 2]
            | pad_f[2:h + 2, 0:w] | pad_f[2:h + 2, 1:w + 1] | pad_f[2:h + 2, 2:w + 2]
        )
        just_outside = (~nz) & any_nz_nbr                                 # :139
        self.result[boundary] = 0                                         # :137
        self.result[just_outside] = -1                                    # :140
        return count                                                      # :142

    def _update_slice(self, ys: np.ndarray, xs: np.ndarray,
                      dx: int, dy: int, distance: int) -> None:
        """`idt(int, int, int, int)`, BinaryInterpolator.java:145-154, over an anti-diagonal."""
        nxs = xs + dx
        nys = ys + dy
        valid = (nxs >= 0) & (nys >= 0) & (nxs < self.w) & (nys < self.h)  # :146-147
        if not valid.any():
            return
        vy, vx = ys[valid], xs[valid]
        value = self.result[nys[valid], nxs[valid]].copy()                # :149
        value += np.where(value < 0, -distance, distance)                 # :151
        current = self.result[vy, vx]
        mask = np.abs(current) > np.abs(value)                            # :152
        self.result[vy[mask], vx[mask]] = value[mask]                     # :153

    def _forward_pass(self) -> None:
        """`:157-162` & `:178-183` — anti-diagonal sweep preserving exact scan dependencies."""
        w, h = self.w, self.h
        for d in range(1, w + h - 1):
            y0 = max(0, d - (w - 1))
            y1 = min(h - 1, d)
            ys = np.arange(y0, y1 + 1)
            xs = d - ys
            self._update_slice(ys, xs, -1, 0, 3)                          # :159, :180
            self._update_slice(ys, xs, -1, -1, 4)                         # :160, :181
            self._update_slice(ys, xs, 0, -1, 3)                          # :161, :182

    def _backward_pass(self) -> None:
        """`:164-169` & `:171-176` — reverse anti-diagonal sweep preserving exact dependencies."""
        w, h = self.w, self.h
        for d in range(w + h - 3, -1, -1):
            y0 = max(0, d - (w - 1))
            y1 = min(h - 1, d)
            ys = np.arange(y0, y1 + 1)
            xs = d - ys
            self._update_slice(ys, xs, 1, 0, 3)                           # :166, :173
            self._update_slice(ys, xs, 1, 1, 4)                           # :167, :174
            self._update_slice(ys, xs, 0, 1, 3)                           # :168, :175

    def propagate(self) -> None:
        """`propagate()`, BinaryInterpolator.java:156-184."""
        self._forward_pass()                                              # :157-162
        self._backward_pass()                                             # :164-169
        self._backward_pass()                                             # :171-176
        self._forward_pass()                                              # :178-183


class BinaryInterpolator:
    """`ij.process.BinaryInterpolator`, BinaryInterpolator.java:18-240."""

    def __init__(self):
        self.idt = None                                                   # :19
        self.w = 0                                                        # :20
        self.h = 0                                                        # :20

    def run(self, image_or_stack, rois=None):
        """`run(ImagePlus, Roi[])` (`:22-61`) and `run(ImageStack)` (`:63-107`)."""
        if rois is not None:
            return self.run_rois(image_or_stack, rois)
        return self.run_stack(image_or_stack)

    def run_rois(self, image, rois):
        """`run(ImagePlus, Roi[])`, BinaryInterpolator.java:22-61."""
        self.w = image.width                                              # :23
        self.h = image.height                                             # :24
        stack = Stack(self.w, self.h, image_plus.GRAY8)                   # :25
        first_index = -1                                                  # :26
        last_index = -1                                                   # :26
        for i in range(1, len(rois)):                                     # :27
            if rois[i] is not None:                                       # :28
                first_index = i if first_index == -1 else first_index     # :29
                last_index = i                                            # :30
        if first_index == -1:                                             # :33
            IJ.error("ROI Interpolator", "At least one selection required.")  # :34
            return                                                        # :35

        for i in range(first_index, last_index + 1):                      # :38
            bp = Plane(np.zeros((self.h, self.w), dtype=np.uint8),
                       image_plus.GRAY8)                                  # :39
            if rois[i] is not None:                                       # :40
                mask = roi_module.get_mask(rois[i])                       # :41
                if mask is not None:
                    bx, by, _bw, _bh = rois[i].bounds_rect()              # :42-43
                    byte_processor.copy_bits(
                        bp, Plane(mask, image_plus.GRAY8),
                        bx, by, blitter.ADD)                              # :41-44
            stack.add_slice(bp.pixels, "")                                # :46
        self.run_stack(stack)                                             # :48

        for i in range(first_index, last_index + 1):                      # :53
            bp = stack.get_processor(1)                                   # :54
            stack.delete_slice(1)                                         # :55
            rois[i] = threshold_to_selection.convert(bp, 255, 255)        # :56-59

    def run_stack(self, stack: Stack):
        """`run(ImageStack)`, BinaryInterpolator.java:63-107."""
        slice_count = stack.size()                                        # :64
        if slice_count < 3:                                               # :65
            IJ.error("Too few slices to interpolate!")                    # :66
            return                                                        # :67

        IJ.show_status("getting signed integer distance transform")        # :70
        self.w = stack.width                                              # :71
        self.h = stack.height                                             # :72
        self.idt = [None] * slice_count                                   # :73
        first = slice_count                                               # :74
        last = -1                                                         # :74

        for z in range(slice_count):                                      # :76
            self.idt[z] = self.get_idt(stack.get_pixels(z + 1))           # :77
            if self.idt[z] is not None:                                   # :78
                if z < first:                                             # :79
                    first = z                                             # :80
                last = z                                                  # :81

        if first == last or last < 0:                                     # :85
            IJ.error("Not enough to interpolate")                         # :86
            return                                                        # :87

        IJ.show_status("calculating weights")                             # :90
        current = 0                                                       # :91
        next_idx = first                                                  # :91
        for z in range(first, last):                                      # :92
            if z == next_idx:                                             # :93
                current = z                                               # :94
                next_idx = z + 1                                          # :95
                while self.idt[next_idx] is None:
                    next_idx += 1
                continue                                                  # :96

            p = stack.get_pixels(z + 1)                                   # :99-100
            weighted = (self.idt[current] * (next_idx - z)
                        + self.idt[next_idx] * (z - current))             # :102-103
            p[weighted >= 0] = 255                                        # :101-104
            IJ.show_progress_index(z - first + 1, last - z)               # :105

    def get_idt(self, pixels: np.ndarray):
        """`getIDT(Object)`, BinaryInterpolator.java:187-193."""
        idt = IDT(self.w, self.h)                                         # :188
        if idt.init(pixels) == 0:                                         # :189
            return None                                                   # :190
        idt.propagate()                                                   # :191
        return idt.result                                                 # :192
