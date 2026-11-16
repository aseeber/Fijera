"""TRANSCRIPTION — ij/plugin/ImageInfo.java, `Image ▸ Show Info... [I]`.

556 lines, one row, and a `PlugIn` (`MENU_ROWS` + `MENU_COMMAND = ImageInfo`).

    Image ▸ Show Info...    ij.plugin.ImageInfo    Menus.java:173

Not an `IJ_Props.txt` row: the `Image` menu's own items are hard-coded, one call per row, in
ij1's menu builder (`Menus.java:167-186`). `Show Info...` is also one of the eleven favourites
`frame_commands.DEFAULT_COMMANDS` carries, so the label is drawn twice and owned once.

WHAT IS TRANSCRIBED
===================
`ImageInfo.run`, `showInfo()` (the no-image arm under R1), `getImageInfo`, `getExifData` (the
filename/directory gates before the install plugin lookup), `getInfo` (all calibration, LUT,
display/pixel value range, stack/hyperstack/composite/virtual, threshold, magnification, path,
screen location, origin, properties, overlay, macro, and ROI sections), `d2s`, `getLutInfo`,
`getDisplayRanges`, `getImageProperties`, and `window_size`; `yy` (`:513-520`) delegates to
`analyzer.update_y` (`Analyzer.updateY`) rather than duplicating it here.

For the no-image arm (`showInfo()`, `:35-58`), R1 (`java_properties.py`,
`docs/adr/0018-refusal-classes.md`) applies to the runtime identity lines: `"Python home: "`
and `"Python version: "` replace `"Java home: "` and `"Java version: "`, and when
`IJ._has_application()` holds, `imagej.version()` + OS/memory info prefixes the output.

When an image is open (`showInfo(imp, info, width, height)`, `:522-526`), `not IJ._has_application()`
routes the formatted text to `IJ.log(info)` (`GraphicsEnvironment.isHeadless()`), and an
installed application opens `TextWindow("Info for " + imp.title, "", lines, width, height)` via
`text_window.open_window` using `text_panel._split_lines(info)` so trailing newlines do not add
an extra empty row (`text_panel.py:981-983`).

NOT TRANSCRIBED, each named where it is
=======================================
* `Exif_Reader` reflective load inside `get_exif_data` (`:105-122`) — `IJ.getClassLoader()`
  reflection onto a Fiji install plugin outside ij1 (`docs/wayfinder/the-scope-floor.md`);
  `get_exif_data` returns `None`.
* `ImageWindow.setMenuBarTime` and `Menus.setMenuBarCount` (`:381-384`) — Mac-only AWT
  menubar timing counters.
* `Overlay.isSelectable` (`:403`) — ADR 0007 §6 keeps `imp.overlay` as a plain list of `Roi`,
  so overlays report `" selectable "`.
* `RotatedRectRoi.getParams` and `EllipseRoi.getParams` (`:418-443`) — ADR 0007 §6 has no
  subclass `getParams()` accessor for those two shapes; both fall through the `Roi` branch,
  where `roi.type_as_string()` already recognizes their subtypes.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import (
    analyzer,
    composite_image,
    curve_fitter,
    float_processor,
    gui,
    image_processor,
    image_window,
    imagej,
    macro,
    prefs,
    roi as roi_mod,
    system_properties,
    text_panel,
    text_window,
)
from pyfiji.ij1.calibration import CUSTOM, UNCALIBRATED_OD
from pyfiji.ij1.ij import IJ, d2s as _ij_d2s, free_memory, get_directory
from pyfiji.ij1.image_plus import (
    COLOR_256,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    hashtable_order,
)
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.lut import NAME_KEY
from pyfiji.ij1.scale_dialog import get_decimal_places
from pyfiji.ij1.window_manager import WindowManager

#: `showInfo(ImagePlus, String, int, int)`, `:522-530` — the title prefix and the three sizes
#: `run` chooses between.
WINDOW_TITLE_PREFIX = "Info for "                                     # :526
WINDOW_WIDE = (450, 600)                                              # :27
WINDOW_TALL = (400, 630)                                              # :30, inc=130
WINDOW_SHORT = (400, 500)                                             # :30, inc=0

#: `showInfo()`, the no-image arm's window — `new TextWindow("Info", s, 600, 300)` at `:57`.
WINDOW_NO_IMAGE = ("Info", 600, 300)                                  # :57

#: `getImageProperties`' skip list, `:544-546`. Four keys, and **they are skipped for two
#: different reasons**: `LUT.nameKey` and `"UniqueName"` are dropped by a `continue` at `:545`
#: while `"ShowInfo"` and `"Slice_Label"` are dropped by the condition at `:546`. The
#: behaviour is identical and the split is ij1's; kept as one tuple because nothing downstream
#: can tell the two halves apart.
#:
#: `LUT.nameKey` is `"CurrentLUT"` (`lut.py:29`), spelled through the constant so this tuple
#: cannot drift from it — and it is the one of the four that `getInfo` prints anyway, four
#: hundred lines later, under the label `"LUT name:"` (`:247-249`).
SKIPPED_PROPERTIES = (NAME_KEY, "UniqueName", "ShowInfo", "Slice_Label")

#: `getImageProperties`' width limit, `:547-550` — a value of 80 characters or more is
#: replaced by its length. **The test is `value.length()<80`**, so exactly 80 is summarised and
#: 79 is printed; and the summary counts the value's characters, not the line's.
PROPERTY_VALUE_LIMIT = 80

#: `getImageInfo`'s separator, `:86` — forty-four hyphens and a newline, inserted between an
#: image's own metadata and the generated block below it.
#:
#: **`run:26` searches for four of them and not forty-four**, which is the finding: any
#: property value holding `"----"` sends this row down the wide-window arm without an info
#: property being present at all. See `window_size`.
SEPARATOR = "--------------------------------------------\n"

#: `getInfo`'s no-selection line, `:417` — the second string `run:29` searches for, and the
#: one that decides 130 px of window height.
NO_SELECTION = "No selection"


def d2s(n):
    """`ImageInfo.d2s(double)`, `:532-534` — `IJ.d2s(n, Tools.getDecimalPlaces(n))`.

    **A private static of this class and not `IJ.d2s`**, and the distinction is the whole of
    it: `IJ.d2s(n)` with no second argument is two decimals for everything, where this one
    asks the number how many it needs. So a pixel width of 1.0 prints as `1` here and as
    `1.00` from `IJ.d2s`, and the `Voxel size:` line of a calibrated stack shows
    `0.1625x0.1625x1` rather than `0.16x0.16x1.00`.

    Fourteen of `getInfo`'s lines go through it and six go through `IJ.d2s` with an explicit
    count, which is why both spellings appear in the same method.

    `get_decimal_places` is imported from `ij1/scale_dialog.py` rather than copied. `ij.util.Tools`
    has no module in this package (`ij1/duplicator.py:195-199`) and each caller normally gets
    its own copy — `ij1/roi_enlarger.py:119` has one — but that one is the **two**-argument
    overload and so a different function, where this would be the same fifteen lines and the
    same `java_double_string` dependency written a second time. One home for one overload.
    """
    return _ij_d2s(n, get_decimal_places(n))                           # :533


def get_lut_info(is_color_lut, is_inverted_lut):
    """getLutInfo, ImageInfo.java:486-495 — the parenthesised note beside the bit depth.

        String lut = "LUT";
        if (imp.getProcessor().isColorLut()) lut = "color " + lut; else lut = "grayscale " + lut;
        if (imp.isInvertedLut()) lut = "inverting " + lut;
        return lut;

    Four outputs from two booleans, and **the two prefixes stack in one order only**: an
    inverting colour LUT reads `"inverting color LUT"`, never `"color inverting LUT"`.

    **The two questions are asked of two different objects**, which is the finding a reader
    would miss: `isColorLut` is the *processor*'s and `isInvertedLut` is the *ImagePlus*'s.
    ij1 keeps both (`ImageProcessor.java`, `ImagePlus.java:1489-1495`) and PyFiji has them on
    one class (`image_plus.is_color_lut` at `:2364`, `is_inverted_lut` at `:2307`), so the
    caller here takes the two answers rather than the image — the seam that keeps this
    function pure and keeps the divergence at the call site where it can be seen.
    """
    lut = "LUT"                                                       # :487
    lut = ("color " if is_color_lut else "grayscale ") + lut          # :488-491
    if is_inverted_lut:                                               # :492
        lut = "inverting " + lut                                      # :493
    return lut                                                        # :494


def get_display_ranges(luts):
    """getDisplayRanges, ImageInfo.java:497-510 — one line per channel, **capped at seven**.

        LUT[] luts = imp.getLuts();
        if (luts==null) return "";
        String s = "Display ranges\\n";
        int n = luts.length;
        if (n>7) n=7;
        for (int i=0; i<n; i++) s += "  " + (i+1) + ": " + d2s(min) + "-" + d2s(max) + "\\n";

    **The cap is silent**: an eight-channel composite prints seven ranges and no note that one
    is missing. ij1's, and the reason this function is worth transcribing at all — it is the
    one place in the whole text where the output is not a function of the input.

    Takes the LUTs rather than the image so the cap and the formatting can be graded without
    one; `luts=None` is ij1's `getLuts()` returning null and answers the empty string, which
    is **not** the same as the `"Display ranges\\n"` header with no rows under it. No arm of
    ij1 produces that second string, and a reader checking would want to know.

    A `Lut` whose range is unset holds `None` (`lut.py:47-48`) where ij1 holds `0.0`; `d2s`
    would raise on it. Not guarded: `getLuts` fills the range from the processor on every
    caller ij1 has, and a guard here would be PyFiji inventing a case.
    """
    if luts is None:                                                  # :499-500
        return ""
    s = "Display ranges\n"                                            # :501
    n = len(luts)                                                     # :502
    if n > 7:                                                         # :503
        n = 7
    for i in range(n):                                                # :504
        s += f"  {i + 1}: {d2s(luts[i].min)}-{d2s(luts[i].max)}\n"    # :507
    return s                                                          # :509


def get_image_properties(props):
    """getImageProperties, ImageInfo.java:536-554 — the image's own property map, as lines.

        String[] props = imp.getPropertiesAsArray();
        if (props==null) return null;
        for (int i=0; i<props.length; i+=2) {
            if (LUT.nameKey.equals(key) || "UniqueName".equals(key)) continue;
            if (key!=null && value!=null && !(key.equals("ShowInfo")||key.equals("Slice_Label"))) {
                if (value.length()<80) s += key + ": " + value + "\\n";
                else s += key + ": <" + value.length() + " characters>\\n";
            }
        }
        return (s.length()>0)?s:null;

    **Two different nulls and the caller can tell them apart from neither.** `null` for an
    image with no properties at all (`:539-540`) and `null` again for one whose every property
    was skipped (`:553`); `getImageInfo:77` tests the result once and treats both as *"no
    property block"*. Returned as `None` here for the same reason — an empty string would be
    a third state ij1 does not have.

    **PyFiji's `properties_as_array` returns `()` where ij1 returns null** (`image_plus.py:1581`),
    so the first of those two nulls arrives here as an empty sequence. Both reach the same
    `None` below, which is why the guard is falsiness rather than an identity test.

    The order is the `Hashtable`'s enumeration order and not insertion order —
    `image_plus.hashtable_order` is what reproduces it, and it is the same order an ImageJ
    TIFF's `prop` block comes out in. So two images with the same properties added in
    different orders print the same lines here, and that is worth knowing because it is the
    opposite of what a Python reader expects of a dict.

    **A long value is summarised by its own length and the key is still printed in full**
    (`:549-550`), so a 4 KB `Info` property becomes one line reading
    `Info: <4096 characters>`.
    """
    if not props:                                                     # :539-540
        return None
    s = ""                                                            # :537
    for i in range(0, len(props), 2):                                 # :541
        key = props[i]                                                # :542
        value = props[i + 1]                                          # :543
        if key in SKIPPED_PROPERTIES:                                 # :544-546
            continue
        if key is None or value is None:                              # :546
            continue
        if len(value) < PROPERTY_VALUE_LIMIT:                         # :547
            s += f"{key}: {value}\n"                                  # :548
        else:                                                         # :549
            s += f"{key}: <{len(value)} characters>\n"                # :550
    return s if s else None                                           # :553


def window_size(info):
    """`run:26-31` — which of three sizes the finished text asks for.

        if (info.contains("----")) showInfo(imp, info, 450, 600);
        else { int inc = info.contains("No selection")?0:130; showInfo(imp, info, 400, 500+inc); }

    Three outcomes and each is a claim about the text rather than about the image:

    * `WINDOW_WIDE` (450×600) — the text has a separator in it, which `getImageInfo:86` puts
      there only when the image carries an `Info` property, a multi-line slice label, EXIF
      data or a property block. So the wide window means *"this image brought metadata"*.
    * `WINDOW_SHORT` (400×500) — the text says `No selection`, so the last block is one line.
    * `WINDOW_TALL` (400×630) — neither, which means there **is** a selection and its block is
      four to seven lines.

    **The separator test is four hyphens and the separator is forty-four** (`SEPARATOR`), so
    any property value holding `"----"` takes the wide arm on its own. A user whose image
    carries a comment with a rule of dashes in it gets a 450×600 window and no metadata block,
    which is ij1's and is the one behaviour here a reading of the constants alone would miss.

    **The two tests are ordered and the first wins**, so a text with both a separator and
    `No selection` is 450×600. Note that is *not* the tallest of the three: `WINDOW_TALL` is
    630, so an image with a selection and no metadata gets a taller window than one with
    both. The wide arm is wider than either and taller than only one of them.
    """
    if "----" in info:                                                # :26
        return WINDOW_WIDE                                            # :27
    if NO_SELECTION in info:                                          # :29
        return WINDOW_SHORT                                           # :30, inc=0
    return WINDOW_TALL                                                # :30, inc=130


def _app_info() -> str:
    """`IJ.getInstance().getInfo() + "\\n \\n"`, ImageJ.java:412-414 under R1."""
    os_name = system_properties.get_property("os.name") or ""
    os_version = system_properties.get_property("os.version") or ""
    return f"{imagej.version()}{os_name} {os_version}; {free_memory()}\n \n"


def _props_info(imp) -> str:
    """`ImagePlus.getPropsInfo()`, ImagePlus.java:1595-1610 — property count + preview keys."""
    if not imp.props:
        return "0"
    info2 = ""
    for key in hashtable_order(list(imp.props)):
        if len(info2) > 50:
            info2 += "..."
            break
        info2 += " " + key
    if len(info2) > 1:
        info2 = " (" + info2[1:] + ")"
    return f"{len(imp.props)}{info2}"


class ImageInfo:
    """ImageInfo, ImageInfo.java:18-556. A `PlugIn`, one row, and no state at all."""

    def run(self, arg=""):
        """run(String), ImageInfo.java:20-33."""
        imp = WindowManager.current_image                             # :21
        if imp is None:                                               # :22
            return self._show_info_no_image()                         # :23
        info = self.get_image_info(imp)                               # :25
        width, height = window_size(info)                             # :26-31
        return self.show_info(imp, info, width, height)               # :27, :30

    def _show_info_no_image(self):
        """showInfo(), ImageInfo.java:35-58 — the no-image arm, R1 applied."""
        s = ""
        if IJ._has_application():                                     # :37
            s += _app_info()                                          # :38
        s += "No images are open\n"                                   # :39
        ij_home = get_directory("imagej") or ""
        py_home = system_properties.get_property("python.home") or ""
        py_ver = system_properties.get_property("python.version") or ""
        s += f"ImageJ home: {ij_home}\n"                              # :41
        s += f"Python home: {py_home}\n"                              # :42, R1
        s += f"Python version: {py_ver}\n"                            # :43, R1
        if gui.screen_bounds_listener is not None:                    # :40
            _, _, sw, sh = gui.screen_bounds()
            s += f"Screen size: {sw}x{sh}\n"                          # :44
        s += f"GUI scale: {_ij_d2s(prefs.get(prefs.GUI_SCALE), 2)}\n"  # :45
        path = prefs.properties_path()                                # :47
        if path is not None:                                          # :48
            s += f"*Custom properties*: {path}\n"                     # :49
        path = prefs.custom_prefs_path()                              # :50
        if path is not None:                                          # :51
            s += f"*Custom preferences*: {path}\n"                    # :52
        title, width, height = WINDOW_NO_IMAGE                        # :57
        return text_window.open_window(
            title, "", text_panel._split_lines(s), width, height)

    def get_image_info(self, imp):
        """getImageInfo(ImagePlus), ImageInfo.java:60-89."""
        from pyfiji.ij1.list_virtual_stack import ListVirtualStack

        ip = imp.processor()                                          # :61
        info_property = None                                          # :62
        is_stack = imp.stack_size() > 1                               # :63
        if is_stack or imp.has_image_stack():                         # :64
            label = imp.slice_label(imp.current_slice)                # :66
            if label is not None and label.find("\n") > 0:            # :67
                info_property = label                                 # :68
        if info_property is None or (
                is_stack and isinstance(imp.planes, ListVirtualStack)):  # :70
            info_property = imp.get_property("Info")                  # :71
            if info_property is None:                                 # :72
                info_property = self.get_exif_data(imp)               # :73
        if imp.get_prop("HideInfo") is None:                          # :75
            properties = get_image_properties(imp.properties_as_array())  # :76
            if properties is not None:                                # :77
                if info_property is not None:                         # :78
                    info_property = properties + "\n" + info_property  # :79
                else:                                                 # :80
                    info_property = properties                        # :81
        info = self.get_info(imp, ip)                                 # :84
        if info_property is not None:                                 # :85
            return info_property + SEPARATOR + info                   # :86
        return info                                                   # :88

    def get_exif_data(self, imp):
        """getExifData(ImagePlus), ImageInfo.java:91-123."""
        fi = imp.original_file_info()                                 # :92
        if fi is None:                                                # :93
            return None                                               # :94
        directory = fi.directory                                      # :95
        name = fi.file_name                                           # :96
        if directory is None:                                         # :97
            return None                                               # :98
        if not name and imp.planes.is_virtual():                      # :99
            name = imp.slice_label(imp.current_slice)                 # :100
        if name is None or not (name.endswith("jpg") or name.endswith("JPG")):  # :101
            return None                                               # :102
        # `:105-122`, reflective load of `Exif_Reader.getMetadata` — outside ij1.
        return None

    def get_info(self, imp, ip=None):
        """getInfo(ImagePlus, ImageProcessor), ImageInfo.java:125-484."""
        if ip is None:
            ip = imp.processor()
        s = ""                                                        # :126
        if IJ._has_application():                                     # :127
            s += _app_info()                                          # :128
        s += f"Title: {imp.title}\n"                                  # :129
        cal = imp.calibration                                         # :130
        stack_size = imp.stack_size()                                 # :131
        channels = imp.n_channels                                     # :132
        slices = imp.n_slices                                         # :133
        frames = imp.n_frames                                         # :134
        xunit = cal.get_x_unit()                                      # :138
        yunit = cal.get_y_unit()                                      # :139
        zunit = cal.get_z_unit()                                      # :140
        non_uniform_units = xunit != yunit                            # :137
        size_str = image_window.image_size_string(
            imp.width, imp.height, stack_size, imp.bytes_per_pixel())
        if cal.scaled():                                              # :141
            xunits = cal.get_units()                                  # :142
            yunits = xunits                                           # :143
            zunits = xunits                                           # :144
            if non_uniform_units:                                     # :145
                xunits = xunit                                        # :146
                yunits = yunit                                        # :147
                zunits = zunit                                        # :148
            pw = imp.width * cal.pixel_width                          # :150
            ph = imp.height * cal.pixel_height                        # :151
            s += f"Width:  {d2s(pw)} {xunits} ({imp.width})\n"        # :152
            s += f"Height:  {d2s(ph)} {yunits} ({imp.height})\n"      # :153
            if slices > 1:                                            # :154
                pd = slices * cal.pixel_depth                         # :155
                s += f"Depth:  {d2s(pd)} {zunits} ({slices})\n"       # :156
            s += f"Size:  {size_str}\n"                               # :158
            x_res = 1.0 / cal.pixel_width                             # :159
            y_res = 1.0 / cal.pixel_height                            # :160
            if x_res == y_res:                                        # :161
                s += f"Resolution:  {d2s(x_res)} pixels per {xunit}\n"  # :162
            else:                                                     # :163
                s += f"X Resolution:  {d2s(x_res)} pixels per {xunit}\n"  # :164
                s += f"Y Resolution:  {d2s(y_res)} pixels per {yunit}\n"  # :165
        else:                                                         # :167
            s += f"Width:  {imp.width} pixels\n"                      # :168
            s += f"Height:  {imp.height} pixels\n"                    # :169
            if stack_size > 1:                                        # :170
                s += f"Depth:  {slices} pixels\n"                     # :171
            s += f"Size:  {size_str}\n"                               # :172
        if stack_size > 1:                                            # :174
            vunit = f"{cal.get_unit()}^3"                             # :175
            if non_uniform_units:                                     # :176
                vunit = f"({xunit} x {yunit} x {zunit})"              # :177
            s += (f"Voxel size: {d2s(cal.pixel_width)}x"
                  f"{d2s(cal.pixel_height)}x{d2s(cal.pixel_depth)} "
                  f"{vunit}\n")                                       # :178
        else:                                                         # :179
            punit = f"{cal.get_unit()}^2"                             # :180
            if non_uniform_units:                                     # :181
                punit = f"({xunit} x {yunit})"                        # :182
            s += (f"Pixel size: {d2s(cal.pixel_width)}x"
                  f"{d2s(cal.pixel_height)} {punit}\n")               # :184

        s += f"ID: {imp.id}\n"                                        # :187
        img_type = imp.image_type                                     # :188
        lut_note = get_lut_info(imp.is_color_lut(), imp.is_inverted_lut())
        if img_type == GRAY8:                                         # :190
            s += f"Bits per pixel: 8 ({lut_note})\n"                  # :191-193
            if channels > 1:                                          # :194
                s += get_display_ranges(imp.get_luts())               # :195
            else:                                                     # :196
                lo, hi = imp.display_range()
                p = imp.plane()
                s += f"Display range: {int(lo)}-{int(hi)}\n"          # :197
                s += f"Pixel value range: {int(p.min())}-{int(p.max())}\n"  # :200
        elif img_type in (GRAY16, GRAY32):                            # :203
            if img_type == GRAY16:                                    # :204
                sign = "signed, " if cal.is_signed_16bit() else "unsigned, "  # :205
                s += f"Bits per pixel: 16 ({sign}{lut_note})\n"       # :206
            else:                                                     # :207
                s += f"Bits per pixel: 32 (float, {lut_note})\n"      # :208
            if channels > 1:                                          # :209
                s += get_display_ranges(imp.get_luts())               # :210
            else:                                                     # :211
                pvr_label = "Pixel value range: "                     # :212
                lo, hi = imp.display_range()                          # :214-215
                dash = " - " if (img_type == GRAY32 or cal.calibrated()) else "-"  # :216-218
                if img_type == GRAY32:                                # :219
                    s += f"Display range: {d2s(lo)}{dash}{d2s(hi)}\n"  # :220
                elif cal.calibrated():                                # :221
                    pvr_label = "Raw pixel value range: "             # :222
                    lo = cal.get_c_value_int(int(lo))                 # :223
                    hi = cal.get_c_value_int(int(hi))                 # :224
                    s += f"Display range: {d2s(lo)}{dash}{d2s(hi)}\n"  # :225
                else:                                                 # :226
                    s += f"Display range: {int(lo)}{dash}{int(hi)}\n"  # :227
                if img_type == GRAY32:                                # :234
                    pmin, pmax = float_processor.find_min_and_max(imp.plane())
                    s += f"{pvr_label}{d2s(pmin)}{dash}{d2s(pmax)}\n"  # :235
                else:
                    p = imp.plane()
                    pmin, pmax = int(p.min()), int(p.max())
                    if image_processor.is_signed_16_bit(ip):          # :230
                        pmin -= 32768                                 # :231
                        pmax -= 32768                                 # :232
                    s += f"{pvr_label}{pmin}{dash}{pmax}\n"           # :237
        elif img_type == COLOR_256:                                   # :240
            s += "Bits per pixel: 8 (color LUT)\n"                    # :241
        elif img_type == COLOR_RGB:                                   # :243
            s += "Bits per pixel: 32 (RGB)\n"                          # :244

        lut_name = imp.get_prop(NAME_KEY)                             # :247
        if lut_name is not None:                                      # :248
            s += f"LUT name: {lut_name}\n"                            # :249

        interval = cal.frame_interval                                 # :250
        fps = cal.fps                                                 # :251
        if stack_size > 1:                                            # :252
            slice_idx = imp.current_slice                             # :254
            number = f"{slice_idx}/{stack_size}"                      # :255
            label = imp.slice_label(slice_idx)                        # :256
            if label is not None and "\n" in label:                   # :257
                label = imp.short_slice_label(slice_idx)              # :258
            if label:                                                 # :259
                label = f" ({label})"                                 # :260
            else:                                                     # :261
                label = ""                                            # :262
            if frames > 1 or interval > 0.0 or fps != 0.0:            # :263
                s += f"Frame: {number}{label}\n"                      # :264
                if fps != 0.0:                                        # :265
                    rounded = math.floor(fps + 0.5)
                    rate_dp = 0 if abs(fps - rounded) < 0.00001 else 5
                    s += f"Frame rate: {_ij_d2s(fps, rate_dp)} fps\n"  # :267
                else:                                                 # :268
                    int_dp = 0 if int(interval) == interval else 5
                    s += f"Frame interval: {_ij_d2s(interval, int_dp)} {cal.get_time_unit()}\n"  # :269
            else:                                                     # :270
                s += f"Image: {number}{label}\n"                      # :271
            if imp.is_hyperstack():                                   # :272
                c_pos, z_pos, t_pos = imp.position
                if channels > 1:                                      # :273
                    s += f"  Channel: {c_pos}/{channels}\n"           # :274
                if slices > 1:                                        # :275
                    s += f"  Slice: {z_pos}/{slices}\n"               # :276
                if frames > 1:                                        # :277
                    s += f"  Frame: {t_pos}/{frames}\n"               # :278
            if imp.composite:                                         # :280
                if not imp.is_hyperstack() and channels > 1:          # :281
                    s += f"  Channels: {channels}\n"                  # :282
                mode = composite_image.mode_as_string(imp)            # :283
                s += f'  Composite mode: "{mode}"\n'                  # :284
            if imp.planes.is_virtual():                               # :286
                from pyfiji.ij1.avi_reader import AVI_Reader
                from pyfiji.ij1.file_info_virtual_stack import FileInfoVirtualStack
                from pyfiji.ij1.list_virtual_stack import ListVirtualStack

                stack_type = "virtual"                                # :287
                if isinstance(imp.planes, AVI_Reader):                # :288
                    stack_type += " (AVI Reader)"                     # :289
                if isinstance(imp.planes, FileInfoVirtualStack):      # :290
                    stack_type += " (FileInfoVirtualStack)"           # :291
                if isinstance(imp.planes, ListVirtualStack):          # :292
                    stack_type += " (ListVirtualStack)"               # :293
                s += f"Stack type: {stack_type}\n"                    # :294
        elif imp.has_image_stack():                                   # :296
            label = imp.short_slice_label(1)                          # :297
            if label:                                                 # :298
                s += f"Image: 1/1 ({label})\n"                        # :299

        if imp._locked:                                               # :302
            s += "**Locked**\n"                                       # :303
        if not imp.is_threshold():                                    # :304
            s += "No threshold\n"                                     # :305
        else:                                                         # :306
            lower = imp.min_threshold                                 # :307
            upper = imp.max_threshold                                 # :308
            uncalibrated = ""                                         # :309
            if cal.calibrated():                                      # :310
                uncalibrated = f" ({int(lower)}-{int(upper)})"        # :311
                lower = cal.get_c_value_int(int(lower))               # :312
                upper = cal.get_c_value_int(int(upper))               # :313
            lut_mode = imp.lut_update_mode                            # :315
            mode = {
                image_processor.BLACK_AND_WHITE_LUT: "B&W",           # :318
                image_processor.NO_LUT_UPDATE: "invisible",           # :319
                image_processor.OVER_UNDER_LUT: "over/under",         # :320
            }.get(lut_mode, "red")                                    # :316
            s += f"Threshold: {d2s(lower)}-{d2s(upper)}{uncalibrated} ({mode})\n"  # :322

        ic = imp.get_canvas()                                         # :324
        mag = ic.get_magnification() if ic is not None else 1.0       # :325
        if mag != 1.0:                                                # :326
            s += f"Magnification: {_ij_d2s(mag, 2)}\n"                # :327
        if ic is not None:                                            # :328
            tf = "true" if ic.get_scale_to_fit() else "false"
            s += f"ScaleToFit: {tf}\n"                                # :329

        value_unit = cal.value_unit                                   # :332
        if cal.calibrated():                                          # :333
            s += " \n"                                                # :334
            curve_fit = cal.function                                  # :335
            s += "Calibration function: "                             # :336
            if curve_fit == UNCALIBRATED_OD:                          # :337
                s += "Uncalibrated OD\n"                              # :338
            elif curve_fit == CUSTOM:                                 # :339
                s += "Custom lookup table\n"                          # :340
            else:                                                     # :341
                s += f"{curve_fitter.F_LIST[curve_fit]}\n"            # :342
            c = cal.coefficients                                      # :343
            if c is not None:                                         # :344
                s += f"  a: {_ij_d2s(c[0], 6)}\n"                     # :345
                s += f"  b: {_ij_d2s(c[1], 6)}\n"                     # :346
                if len(c) >= 3:                                       # :347
                    s += f"  c: {_ij_d2s(c[2], 6)}\n"                 # :348
                if len(c) >= 4:                                       # :349
                    s += f"  c: {_ij_d2s(c[3], 6)}\n"                 # :350
                if len(c) >= 5:                                       # :351
                    s += f"  c: {_ij_d2s(c[4], 6)}\n"                 # :352
            s += f'  Unit: "{value_unit}"\n'                          # :354
        elif value_unit is not None and value_unit != "Gray Value":   # :355
            s += "Calibration function: None\n"                       # :356
            s += f'  Unit: "{value_unit}"\n'                          # :357
        else:                                                         # :358
            s += "Uncalibrated\n"                                     # :359

        fi = imp.original_file_info()                                 # :361
        if fi is not None:                                            # :362
            if fi.url:                                                # :363
                s += f"URL: {fi.url}\n"                               # :364
            else:                                                     # :365
                default_dir = (
                    (system_properties.get_property("user.dir") or "")
                    if not fi.directory else "")                      # :366
                if default_dir:                                       # :367
                    default_dir = default_dir.replace("\\", "/") + "/"  # :368-369
                s += f"Path: {default_dir}{fi.file_path()}\n"         # :371

        win = imp.get_window()                                        # :375
        if win is not None:                                           # :376
            lx, ly = win.bounds()[:2]                                 # :377
            scr_bounds = None
            if gui.screen_device_bounds_listener is not None:         # :378
                scr_bounds = gui.get_screen_bounds((lx, ly))
            if scr_bounds is None and gui.screen_bounds_listener is not None:
                scr_bounds = gui.screen_bounds()
            if scr_bounds is not None:
                bx, by, bw, bh = scr_bounds
                s += f"Screen location: {lx - bx},{ly - by} ({bw}x{bh})\n"  # :379

        z_origin = f",{d2s(cal.z_origin)}" if (stack_size > 1 or cal.z_origin != 0.0) else ""
        origin = f"{d2s(cal.x_origin)},{d2s(cal.y_origin)}{z_origin}"  # :387
        if origin != "0,0" or cal.get_invert_y():                     # :388
            s += f"Coordinate origin:  {origin}\n"                    # :389
        if cal.get_invert_y():                                        # :390
            s += "Inverted y coordinates\n"                           # :391

        pinfo = _props_info(imp)                                      # :393
        if pinfo != "0":                                              # :394
            s += f"Properties: {pinfo}\n"                             # :395
        else:                                                         # :396
            s += "No properties\n"                                    # :397

        overlay = imp.overlay                                         # :399
        if overlay is not None:                                       # :400
            n = len(overlay)                                          # :401
            elements = " element" if n == 1 else " elements"          # :402
            selectable = " selectable "                               # :403, ADR 0007 §6
            hidden = " (hidden)" if imp.hide_overlay else ""          # :404
            s += f"Overlay: {n}{selectable}{elements}{hidden}\n"      # :405
        else:                                                         # :406
            s += "No overlay\n"                                       # :407

        if Interpreter.get_instance() is not None:                    # :409-410
            batch = " in batch mode" if macro.is_batch_mode() else ""
            s += f"Macro is running{batch}\n"                         # :411

        roi = imp.roi                                                 # :413
        if roi is None:                                               # :414
            if cal.calibrated():                                      # :415
                s += " \n"                                            # :416
            s += "No selection\n"                                     # :417
        else:                                                         # :443
            s += " \n"                                                # :444
            s += f"{roi.type_as_string()} Selection"                  # :445
            points = None                                             # :446
            if roi.type == roi_mod.POINT:                             # :447
                npoints = len(roi.xs)                                 # :448
                suffix = "s)" if npoints > 1 else ")"                 # :449
                points = f" ({npoints} point{suffix}"                 # :450
            name = roi.name                                           # :452
            if name is not None:                                      # :453
                s += f' ("{name}")'                                   # :454
                if points is not None:                                # :455
                    s += f"\n {points}"
            elif points is not None:                                  # :456
                s += points                                           # :457
            s += "\n"                                                 # :458
            if roi.type == roi_mod.LINE:                              # :459
                x1d, y1d, x2d, y2d = roi_mod.line_ends(roi)           # :460
                s += f"  X1: {_ij_d2s(cal.get_x(x1d))}\n"             # :461
                s += f"  Y1: {_ij_d2s(cal.get_y_with_height(y1d, imp.height))}\n"  # :462
                s += f"  X2: {_ij_d2s(cal.get_x(x2d))}\n"             # :463
                s += f"  Y2: {_ij_d2s(cal.get_y_with_height(y2d, imp.height))}\n"  # :464
            else:                                                     # :465
                rx, ry, rw, rh = roi.float_bounds()                   # :466
                decimals = (
                    0 if (rx == int(rx) and ry == int(ry)
                          and rw == int(rw) and rh == int(rh))
                    else 2)                                           # :467-468
                if cal.scaled():                                      # :469
                    s += f"  X: {_ij_d2s(cal.get_x(rx))} ({_ij_d2s(rx, decimals)})\n"  # :470
                    s += (f"  Y: {_ij_d2s(cal.get_y_with_height(ry, imp.height))} "
                          f"({_ij_d2s(analyzer.update_y(ry, imp.height), decimals)})\n")  # :471
                    s += f"  Width: {_ij_d2s(rw * cal.pixel_width)} ({_ij_d2s(rw, decimals)})\n"  # :472
                    s += f"  Height: {_ij_d2s(rh * cal.pixel_height)} ({_ij_d2s(rh, decimals)})\n"  # :473
                else:                                                 # :474
                    s += f"  X: {_ij_d2s(rx, decimals)}\n"            # :475
                    s += f"  Y: {_ij_d2s(analyzer.update_y(ry, imp.height), decimals)}\n"  # :476
                    s += f"  Width: {_ij_d2s(rw, decimals)}\n"        # :477
                    s += f"  Height: {_ij_d2s(rh, decimals)}\n"       # :478

        return s                                                      # :483

    def show_info(self, imp, info, width, height):
        """showInfo(ImagePlus, String, int, int), ImageInfo.java:522-530."""
        if not IJ._has_application():                                 # :523
            IJ.log(info)                                              # :524
            return None
        return text_window.open_window(                               # :526
            f"{WINDOW_TITLE_PREFIX}{imp.title}", "",
            text_panel._split_lines(info), width, height)


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, moved from `MENU_GAPS` to `MENU_ROWS`.
MENU_ROWS = {
    "Show Info...": "",                                               # Menus.java:173
}

#: The class that label runs — `executer.ROW_DECLARATIONS`' second name.
MENU_COMMAND = ImageInfo
