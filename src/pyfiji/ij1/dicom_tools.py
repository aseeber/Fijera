"""TRANSCRIPTION — ij/util/DicomTools.java, DICOM stack sorting, voxel depth, and tag lookup.

169 lines (`DicomTools.java:7-169`). Five public/package helpers over DICOM metadata stored
in slice labels or the `Info` property:

* `sort` (`:12-24`) — sorts a DICOM stack (resident `Stack` or `VirtualStack`) by image
  number (`0020,0013`) within a single series (`0020,0011`), checking `0028,1053` rescale
  slope on 16-bit virtual stacks (`:41-69`).
* `get_voxel_depth` (`:97-116`) — computes slice spacing from the z-coordinate of tag
  `0020,0032` (Image Position (Patient)) on the first and last slices.
* `get_tag` (`:120-130`, `:152-167`) — looks up a `"gggg,eeee"` tag from the current
  slice's label or the image's `"Info"` property, skipping sequence lines (`>` at index
  `+11`).
* `get_tag_name` (`:133-135`) — delegates to `DICOM.getTagName` (`dicom.get_tag_name`).
"""
from __future__ import annotations

import math

from pyfiji.ij1 import dicom, image_stack, prefs
from pyfiji.ij1.ij import d2s

#: `DicomTools.java:8` — zero-pad width for numeric image-number and slice-index sort keys.
MAX_DIGITS = 5

#: `DicomTools.java:9` — `private static String[] sliceLabels;` shared between
#: `getSortStrings` and `sortStack` / `VirtualStack.sortDicom`.
_slice_labels: list[str | None] | None = None


def _parse_double(s: str | None, default_value: float = float("nan")) -> float:
    """`Tools.parseDouble(String, double)` — NaN or `default_value` on unparseable text."""
    if s is None:
        return default_value
    try:
        return float(s.strip())
    except ValueError:
        return default_value


def sort(stack):
    """`DicomTools.sort(ImageStack)`, `DicomTools.java:12-24` — sort by image number."""
    from pyfiji.ij1 import folder_opener

    if stack.size() == 1:                                       # :14
        return stack
    strings = _get_sort_strings(stack, "0020,0013")             # :15
    if strings is None:                                         # :16
        return stack
    folder_opener.sort(strings)                                 # :17
    if stack.is_virtual():                                      # :19
        stack2 = stack.sort_dicom(strings, _slice_labels, MAX_DIGITS)  # :20
    else:
        stack2 = _sort_stack(stack, strings)                    # :22
    return stack2 if stack2 is not None else stack              # :23


def _sort_stack(stack, strings: list[str]):
    """`DicomTools.sortStack(ImageStack, String[])`, `DicomTools.java:26-36`."""
    ip = stack.get_processor(1)                                 # :27
    stack2 = image_stack.Stack(
        ip.width, ip.height, stack.image_type, palette=ip.palette
    )                                                           # :28
    for i in range(stack.size()):                               # :29
        tail = strings[i][len(strings[i]) - MAX_DIGITS:]        # :30
        slice_idx = int(_parse_double(tail, 0.0))               # :30
        if slice_idx == 0:                                      # :31
            return None
        label = _slice_labels[slice_idx - 1] if _slice_labels is not None else None
        stack2.add_slice(stack.get_pixels(slice_idx), label)    # :32
    stack2.update(stack.get_processor(1))                       # :34
    return stack2                                               # :35


def _get_sort_strings(stack, tag: str) -> list[str] | None:
    """`DicomTools.getSortStrings(ImageStack, String)`, `DicomTools.java:38-71`."""
    global _slice_labels

    series = _get_series_number(_get_slice_label(stack, 1))     # :39
    n = stack.size()                                            # :40
    if stack.is_virtual():                                      # :41
        check_rescale_slope = stack.get_bit_depth() == 16
    else:
        check_rescale_slope = False
    if dicom.ignore_rescale_slope:                              # :42-43
        check_rescale_slope = False
    show_error = False                                          # :44
    values = [""] * n                                           # :45
    _slice_labels = [None] * n                                  # :46
    for i in range(1, n + 1):                                   # :47
        tags = _get_slice_label(stack, i)                       # :48
        if tags is None:                                        # :49
            return None
        _slice_labels[i - 1] = tags                             # :50
        value = _get_numeric_tag(tags, tag)                     # :51
        if math.isnan(value):                                   # :52
            if show_error:                                      # :54
                _rescale_slope_error(stack)
            return None                                         # :55
        if _get_series_number(tags) != series:                  # :57
            if show_error:                                      # :59
                _rescale_slope_error(stack)
            return None                                         # :60
        values[i - 1] = _to_string(value, MAX_DIGITS) + _to_string(i, MAX_DIGITS)  # :62
        if check_rescale_slope:                                 # :63
            rescale_slope = _get_numeric_tag(tags, "0028,1053")  # :64
            if rescale_slope != 1.0:                            # :65
                show_error = True                               # :66
    if show_error:                                              # :69
        _rescale_slope_error(stack)
    return values                                               # :70


def _rescale_slope_error(stack) -> None:
    """`DicomTools.rescaleSlopeError(ImageStack)`, `DicomTools.java:73-75`."""
    stack.set_bit_depth(32)                                     # :74


def _to_string(value: float, width: int) -> str:
    """`DicomTools.toString(double, int)`, `DicomTools.java:77-80`."""
    s = "       " + d2s(value, 0)                               # :78
    return s[len(s) - MAX_DIGITS:]                              # :79


def _get_slice_label(stack, n: int) -> str | None:
    """`DicomTools.getSliceLabel(ImageStack, int)`, `DicomTools.java:82-93`."""
    info = stack.get_slice_label(n)                             # :83
    if (info is None or len(info) < 100) and stack.is_virtual():  # :84
        directory = stack.get_directory()                       # :85
        name = stack.get_file_name(n)                           # :86
        info = dicom.get_info(directory + name)                 # :87-88
        if info is not None:                                    # :89
            info = name + "\n" + info                           # :90
    return info                                                 # :92


def get_voxel_depth(stack) -> float:
    """`DicomTools.getVoxelDepth(ImageStack)`, `DicomTools.java:97-116`."""
    if stack.is_virtual():                                      # :98
        stack.get_processor(1)
    pos0 = get_tag_from_header(stack.get_slice_label(1), "0020,0032")  # :99
    voxel_depth = -1.0                                          # :101
    if pos0 is not None:                                        # :102
        sep = "\\"
        xyz = pos0.split(sep)                                   # :103
        if len(xyz) != 3:                                       # :104
            return voxel_depth
        z0 = float(xyz[2])                                      # :105
        if stack.is_virtual():                                  # :106
            stack.get_processor(stack.size())
        posn = get_tag_from_header(stack.get_slice_label(stack.size()), "0020,0032")  # :107
        if posn is None:                                        # :108
            return voxel_depth
        xyz = posn.split(sep)                                   # :109
        if len(xyz) != 3:                                       # :110
            return voxel_depth
        zn = float(xyz[2])                                      # :111
        denom = stack.size() - 1
        if denom == 0:                                          # :112, IEEE 754 /0
            if zn == z0:
                voxel_depth = float("nan")
            else:
                voxel_depth = float("inf")
        else:
            voxel_depth = abs((zn - z0) / denom)                # :112
    return voxel_depth                                          # :115


def get_tag(imp, tag_id: str) -> str | None:
    """`DicomTools.getTag(ImagePlus, String)`, `DicomTools.java:120-130`."""
    if imp is None or isinstance(imp, str):
        return get_tag_from_header(imp, tag_id)
    metadata = None                                             # :121
    if imp.stack_size() > 1:                                    # :122
        if hasattr(imp.planes, "is_virtual") and imp.planes.is_virtual():
            label = imp.planes.get_slice_label(imp.current_slice)  # :124
        else:
            label = imp.slice_label(imp.current_slice)          # :124
        if label is not None and label.find("\n") > 0:          # :125
            metadata = label
    if metadata is None:                                        # :127
        obj = imp.get_property("Info")                          # :128
        metadata = obj if isinstance(obj, str) else None
    return get_tag_from_header(metadata, tag_id)                # :129


def get_tag_name(tag_id: str) -> str | None:
    """`DicomTools.getTagName(String)`, `DicomTools.java:133-135`."""
    return dicom.get_tag_name(tag_id)                           # :134


def _get_series_number(tags: str | None) -> float:
    """`DicomTools.getSeriesNumber(String)`, `DicomTools.java:137-141`."""
    series = _get_numeric_tag(tags, "0020,0011")                # :138
    if math.isnan(series):                                      # :139
        series = 0.0
    return series                                               # :140


def _get_numeric_tag(hdr: str | None, tag: str) -> float:
    """`DicomTools.getNumericTag(String, String)`, `DicomTools.java:143-150`."""
    value = get_tag_from_header(hdr, tag)                       # :144
    if value is None:                                           # :145
        return float("nan")
    index3 = value.find("\\")                                   # :146
    if index3 > 0:                                              # :147
        value = value[:index3]                                  # :148
    return _parse_double(value)                                 # :149


def get_tag_from_header(hdr: str | None, tag: str) -> str | None:
    """`DicomTools.getTag(String, String)`, `DicomTools.java:152-167`."""
    if hdr is None:                                             # :153
        return None
    index1 = hdr.find(tag)                                      # :154
    if index1 == -1:                                            # :155
        return None
    if index1 + 11 < len(hdr) and hdr[index1 + 11] == ">":      # :157
        index1 = hdr.find(tag, index1 + 10)                     # :159
        if index1 == -1:                                        # :160
            return None
    index1 = hdr.find(":", index1)                              # :162
    if index1 == -1:                                            # :163
        return None
    index2 = hdr.find("\n", index1)                             # :164
    if index2 == -1:
        return hdr[index1 + 1:]
    return hdr[index1 + 1:index2]                               # :165-166
