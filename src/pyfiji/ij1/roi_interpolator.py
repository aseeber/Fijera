"""TRANSCRIPTION — ij/plugin/RoiInterpolator.java, interpolates ROIs across Z-slices
in the ROI Manager.

Builds a minimal binary stack spanning `[xmin..xmax, ymin..ymax]` and `[zmin..zmax]`
from all slice-associated ROIs in `RoiManager`, runs `BinaryInterpolator.run(stack)`,
converts each interpolated binary slice back into a `Roi` via `ThresholdToSelection`,
and adds the generated ROIs back to `RoiManager` followed by `sort`.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (
    binary_interpolator,
    image_plus,
    image_processor,
    roi as roi_module,
    roi_manager,
    threshold_to_selection,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.image_stack import Stack

_INT_MAX_VALUE = 2147483647


class RoiInterpolator:
    """`ij.plugin.RoiInterpolator`, RoiInterpolator.java:16-105."""

    def __init__(self):
        self.idt = None                                                   # :17
        self.w = 0                                                        # :18
        self.h = 0                                                        # :18

    def run(self, arg: str = "") -> None:
        """`run(String)`, RoiInterpolator.java:20-104."""
        roiman = roi_manager.get_instance()                               # :21
        if roiman is None or roiman.get_count() < 2:                      # :22
            IJ.error("RoiInterpolator",
                     "Please populate the ROI Manager with at least two ROIs")  # :23
            return                                                        # :24
        rois = roiman.get_rois_as_array()                                 # :26
        xmax = 0                                                          # :27
        xmin = _INT_MAX_VALUE                                             # :28
        ymax = 0                                                          # :29
        ymin = _INT_MAX_VALUE                                             # :30
        zmax = 1                                                          # :31
        zmin = _INT_MAX_VALUE                                             # :32
        template_slices: list[int] = []                                   # :33
        for roi in rois:                                                  # :34
            slice_num = roi_manager.get_slice_number(roi.name or "")      # :35
            if slice_num not in template_slices:                          # :36
                template_slices.append(slice_num)                         # :37
            if slice_num == 0:                                            # :38
                continue                                                  # :39
            zmin = min(slice_num, zmin)                                   # :40
            zmax = max(slice_num, zmax)                                   # :41
            bx, by, bw, bh = roi.bounds_rect()                            # :42
            xmin = min(xmin, bx)                                          # :43
            ymin = min(ymin, by)                                          # :44
            xmax = max(xmax, bx + bw)                                     # :45
            ymax = max(ymax, by + bh)                                     # :46
        if len(template_slices) < 2:                                      # :48
            IJ.error("RoiInterpolator",
                     "ROIs are all on the same slice, nothing to interpolate")  # :49
            return                                                        # :50

        # create the binary stack                                         # :52
        stack_w = xmax - xmin + 1                                         # :53
        stack_h = ymax - ymin + 1                                         # :54
        n_slices = zmax - zmin + 1                                        # :55
        stack = Stack(stack_w, stack_h, image_plus.GRAY8)                 # :56
        for s in range(n_slices):                                         # :57
            bp = Plane(np.zeros((stack_h, stack_w), dtype=np.uint8),
                       image_plus.GRAY8)                                  # :58
            for roi in rois:                                              # :60
                slice_num = roi_manager.get_slice_number(roi.name or "")  # :61
                if slice_num == zmin + s:                                 # :62
                    bx, by, _bw, _bh = roi.bounds_rect()                  # :63
                    roi.set_location(bx - xmin, by - ymin)                # :64
                    rect = roi.bounds_rect()                              # :65
                    if roi.type == roi_module.RECTANGLE:                  # :66
                        bp = image_processor.fill(bp, rect, 255)          # :67
                    else:                                                 # :68
                        mask = roi_module.get_mask(roi)
                        clipped = (image_processor.set_roi_mask(bp, rect, mask)
                                   if mask is not None else None)
                        bp = image_processor.fill(bp, rect, 255, clipped)  # :69
            stack.add_slice(bp.pixels, str(s))                            # :72

        # do the binary interpolation                                     # :74
        bi = binary_interpolator.BinaryInterpolator()                     # :75
        bi.run(stack)                                                     # :76

        # get the ROIs                                                    # :79
        for s in range(n_slices):                                         # :82
            if (s + zmin) in template_slices:                             # :83
                continue                                                  # :84
            bp = stack.get_processor(s + 1)                               # :85
            roi = threshold_to_selection.convert(bp, 255, 255)            # :86-88
            if roi is None:                                               # :89
                IJ.error("RoiInterpolator",
                         f"Unable to interpolate slice {s + 1}. More\n"
                         "intermediate ROIs needed.")                     # :90
                return                                                    # :91
            roi.set_position(s + zmin)                                    # :93
            bx, by, _bw, _bh = roi.bounds_rect()                          # :94
            roi.set_location(bx + xmin, by + ymin)                        # :95
            roiman.add_roi(roi)                                           # :96

        for roi in rois:                                                  # :98
            bx, by, _bw, _bh = roi.bounds_rect()                          # :99
            roi.set_location(bx + xmin, by + ymin)                        # :100
        roiman.run_command("sort")                                        # :102
        IJ.show_status("ROIs interpolated")                               # :103
