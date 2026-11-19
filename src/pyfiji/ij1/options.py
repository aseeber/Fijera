"""TRANSCRIPTION — ij/plugin/Options.java, `Edit ▸ Options`' seven ij1-backed rows.

One class, seven arguments (`fresh-start`, `misc`, `line`, `io`, `conv`, `dicom`, `reset`),
all seven built.

FOUR SETTINGS IN `Conversions...`, AND UNREAD STATICS ELSEWHERE
==============================================================
Three of `Conversions...`'s four settings are read elsewhere (`ImageConverter.doScaling`,
`Prefs.calibrateConversions`, `Prefs.fullRange16bitInversions`); the fourth
(`ColorProcessor` weighting factors) is stored faithfully while `TypeConverter.convertRGBToByte`
still hard-codes thirds (`NOT_TRANSCRIBED["weights"]`).

The other six arms follow the same rule: settings whose readers exist (`Line.setWidth`,
`FloatBlitter.divideByZeroValue`, `IJ.hideProcessStackDialog`, `FileSaver.jpegQuality`,
`Prefs.transparentIndex`, `Prefs.defaultResultsExtension` / `.options.ext`,
`Prefs.intelByteOrder`, `Prefs.useJFileChooser`, `Prefs.reverseNextPreviousOrder`,
`Prefs.nonBlockingFilterDialogs`, `Prefs.doNotSaveWindowLocations`, `ResultsTable.saveColumnHeaders`,
`Prefs.blackBackground`, `Commands.closeAll`, `Analyzer.resetCounter`, `RoiManager.reset`)
write directly to those targets; remaining flags with no downstream reader yet
(`usePointerCursor`, `moveToMisc`, `runSocketListener`, `enhancedLineTool`, `debugMode`,
`skipRawDialog`, `copyColumnHeaders`, `noRowNumbers`, `dontSaveHeaders`,
`dontSaveRowNumbers`, `openDicomsAsFloat`, `ignoreRescaleSlope`, `fixedDicomScaling`,
`rotateYZ`, `flipXZ`, `resetPreferences`) are stored faithfully in `prefs.OPTIONS` /
`prefs.OPTIONS2` or module-level statics.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import color_processor, prefs
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, URL2, d2s
from pyfiji.ij1.image_converter import get_do_scaling, set_do_scaling

#: `Prefs.java:43-51` — `prefs.options` bit masks not declared on `prefs.py`.
USE_POINTER_MASK = 1 << 0
COPY_HEADERS_MASK = 1 << 18
NO_ROW_NUMBERS_MASK = 1 << 19
MOVE_TO_MISC_MASK = 1 << 20
RUN_SOCKET_LISTENER_MASK = 1 << 22
ROTATE_YZ_MASK = 1 << 24
FLIP_XZ_MASK = 1 << 25

#: `Prefs.java:56-62` — `prefs.options2` bit masks not declared on `prefs.py`.
ENHANCED_LINE_TOOL_MASK = 1 << 3
SKIP_RAW_DIALOG_MASK = 1 << 4
IGNORE_RESCALE_SLOPE_MASK = 1 << 11
FIXED_DICOM_SCALING_MASK = 1 << 13

#: In-memory mirrors for `Prefs` / `IJ` flags whose classes carry no writable field yet.
dont_save_headers = False
dont_save_row_numbers = False
jfile_chooser_setting_changed = False
set_ij_menu_bar = False
open_dicoms_as_float = False
debug_mode = False
reset_preferences = False

#: Shortfalls left behind inside built arms. `weights` is the one entry here:
#: `TypeConverter.convertRGBToByte` still hard-codes thirds while `Conversions...`
#: stores custom weights faithfully.
NOT_TRANSCRIBED = {
    "weights": "TypeConverter.convertRGBToByte (TypeConverter.java:95-117), whose "
               "weights come from ColorProcessor.getWeightingFactors while PyFiji's "
               "type_converter.RGB_WEIGHTS is a literal. So PyFiji stores the weighted "
               "triple faithfully and no conversion here reads it yet; "
               "ij.plugin.Converter's RGB rows are where that closes",
}

#: Every label `ij.plugin.Options` answers, keyed to the argument the command table sends.
#: Read off `docs/wayfinder/command-inventory.tsv`, where the argument is the props value —
#: including **the trailing space in `Reset... `**, which is `IJ_Props.txt`'s and not a typo
#: here. `browser_launcher.py`'s header has the general form of that hazard.
LABELS = {
    "Conversions...": "conv",
    "DICOM...": "dicom",
    "Input/Output...": "io",
    "Line Width...": "line",
    "Misc...": "misc",
    "Fresh Start": "fresh-start",
    "Reset... ": "reset",
}

#: All seven rows run.
BUILT_LABELS = tuple(LABELS)


def _get_option_bit(word_key, mask):
    return bool(prefs.get(word_key) & mask)


def _set_option_bit(word_key, mask, value):
    word = prefs.get(word_key)
    if value:
        word |= mask
    else:
        word &= ~mask
    prefs.set(word_key, word)


def _java_int(value):
    """Java `(int)(double)` narrowing cast, turning NaN into 0."""
    if math.isnan(value):
        return 0
    if value >= 2147483647.0:
        return 2147483647
    if value <= -2147483648.0:
        return -2147483648
    return int(value)


def _format_float(value):
    """Java `"" + (float)value` string formatting for `FloatBlitter.divideByZeroValue`."""
    if math.isnan(value):
        return "NaN"
    if value == float("inf"):
        return "Infinity"
    if value == float("-inf"):
        return "-Infinity"
    return str(float(np.float32(value)))


class Options:
    """Options, Options.java:13-263. A `PlugIn`: `run(arg)` and nothing else."""

    def run(self, arg):
        """run(String), Options.java:15-30.

        **Two chains, not one, and the shape is transcribed** because ij1's is odd enough
        that flattening it would be a silent change. `fresh-start` is tested by a bare `if`
        that returns; the remaining six start a *second* chain whose first arm is another
        bare `if` and whose other five are `else if`. Every arm returns, so no arm can fall
        into the next and the two chains behave as one.

        **And there is no `else`** (`:30`), so an unknown argument returns having done
        nothing.
        """
        if arg == "fresh-start":                               # :16-17
            self.fresh_start()
            return
        if arg == "misc":                                      # :18-19
            self.misc_options()
            return
        elif arg == "line":                                    # :20-21
            self.line_width()
            return
        elif arg == "io":                                      # :22-23
            self.io()
            return
        elif arg == "conv":                                    # :24-25
            self.conversions()
            return
        elif arg == "dicom":                                   # :26-27
            self.dicom()
            return
        elif arg == "reset":                                   # :28-29
            self.reset()
            return
        # :30 — no `else`.

    def misc_options(self):
        """miscOptions, Options.java:33-93 — `Edit ▸ Options ▸ Misc...`."""
        global set_ij_menu_bar, debug_mode

        from pyfiji.ij1 import blitter, ij as ij_module          # noqa: PLC0415

        key = "command" if IJ.is_macintosh() else "control"    # :34
        gd = GenericDialog("Miscellaneous Options")            # :35
        gd.add_string_field("Divide by zero value:",           # :36
                            _format_float(blitter.divide_by_zero()), 10)
        gd.add_checkbox("Use pointer cursor",                  # :37
                        _get_option_bit(prefs.OPTIONS, USE_POINTER_MASK))
        gd.add_checkbox("Hide \"Process Stack?\" dialog",      # :38
                        ij_module.hide_process_stack_dialog)
        gd.add_checkbox("Require " + key + " key for shortcuts",  # :39
                        prefs.bit(prefs.REQUIRE_CONTROL_BIT))
        gd.add_checkbox("Move isolated plugins to Misc. menu",  # :40
                        _get_option_bit(prefs.OPTIONS, MOVE_TO_MISC_MASK))
        if not IJ.is_mac_osx():                                # :41
            gd.add_checkbox("Run single instance listener",    # :42
                            _get_option_bit(prefs.OPTIONS, RUN_SOCKET_LISTENER_MASK))
        gd.add_checkbox("Enhanced line tool",                  # :43
                        _get_option_bit(prefs.OPTIONS2, ENHANCED_LINE_TOOL_MASK))
        gd.add_checkbox("Reverse CZT order of \">\" and \"<\"",  # :44
                        prefs.bit(prefs.REVERSE_NEXT_PREVIOUS_ORDER_BIT))
        if IJ.is_mac_osx():                                    # :45
            gd.add_checkbox("Don't set Mac menu bar", not set_ij_menu_bar)  # :46
        if IJ.is_linux():                                      # :47
            gd.add_checkbox("Save window locations",           # :48
                            not prefs.bit(prefs.DO_NOT_SAVE_WINDOW_LOCS_BIT))
        gd.add_checkbox("Non-blocking filter dialogs",         # :49
                        prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT))
        gd.add_checkbox("Debug mode", debug_mode)              # :50
        gd.add_help(URL2 + "/docs/menus/edit.html#misc")       # :52
        gd.show_dialog()                                       # :53
        if gd.was_canceled:                                    # :54-55
            return

        div_value = gd.get_next_string()                       # :57
        lower = div_value.lower()
        if lower in ("infinity", "infinite"):                  # :58-59
            prefs.set(prefs.DIV_BY_ZERO_VALUE, float("inf"))
        elif lower == "nan":                                   # :60-61
            prefs.set(prefs.DIV_BY_ZERO_VALUE, float("nan"))
        elif lower == "max":                                   # :62-63
            prefs.set(prefs.DIV_BY_ZERO_VALUE, float(np.finfo(np.float32).max))
        else:                                                  # :64-70
            try:
                f = float(np.float32(float(div_value.strip())))
            except ValueError:
                f = None
            if f is not None:
                prefs.set(prefs.DIV_BY_ZERO_VALUE, f)
        IJ.register(blitter)                                   # :71

        _set_option_bit(prefs.OPTIONS, USE_POINTER_MASK, gd.get_next_boolean())  # :73
        ij_module.hide_process_stack_dialog = gd.get_next_boolean()              # :74
        _set_option_bit(prefs.OPTIONS, prefs.REQUIRE_CONTROL_BIT.mask,
                        gd.get_next_boolean())                 # :75
        _set_option_bit(prefs.OPTIONS, MOVE_TO_MISC_MASK, gd.get_next_boolean())  # :76
        if not IJ.is_mac_osx():                                # :77-78
            _set_option_bit(prefs.OPTIONS, RUN_SOCKET_LISTENER_MASK,
                            gd.get_next_boolean())
        _set_option_bit(prefs.OPTIONS2, ENHANCED_LINE_TOOL_MASK,
                        gd.get_next_boolean())                 # :79
        _set_option_bit(prefs.OPTIONS2, prefs.REVERSE_NEXT_PREVIOUS_ORDER_BIT.mask,
                        gd.get_next_boolean())                 # :80
        if IJ.is_mac_osx():                                    # :81-82
            set_ij_menu_bar = not gd.get_next_boolean()
        if IJ.is_linux():                                      # :83-84
            _set_option_bit(prefs.OPTIONS2, prefs.DO_NOT_SAVE_WINDOW_LOCS_BIT.mask,
                            not gd.get_next_boolean())
        _set_option_bit(prefs.OPTIONS2, prefs.NON_BLOCKING_DIALOGS_BIT.mask,
                        gd.get_next_boolean())                 # :85
        debug_mode = gd.get_next_boolean()                     # :86, IJ.setDebugMode
        # :87-92 — `if (IJ.recording() && IJ.isMacOSX())` is false on ADR 0001's Windows target.

    def line_width(self):
        """lineWidth, Options.java:95-114 — `Edit ▸ Options ▸ Line Width...`."""
        from pyfiji.ij1 import line as line_module             # noqa: PLC0415
        from pyfiji.ij1.window_manager import WindowManager    # noqa: PLC0415

        gd = GenericDialog("Default Line Width")               # :96
        gd.add_numeric_field("Line width: ", line_module.get_width(), 0)  # :97
        gd.set_insets(5, 2, 0)                                 # :98
        gd.add_message(                                        # :99
            "Sets the default line selection width.\n"
            "Press 'y' (Edit>Selection>Properties)\n"
            "to change the width of the current\n"
            "line selection.")
        gd.show_dialog()                                       # :100
        if gd.was_canceled:                                    # :101-102
            return
        width = _java_int(gd.get_next_number())                # :103
        line_module.set_width(width)                           # :104
        # :105 — `LineWidthAdjuster.update()` is omitted per `line_width_adjuster.py:91`.
        imp = WindowManager.current_image                      # :106
        if imp is not None:                                    # :107, imp.isProcessor()
            # :108-109 — `ip.setLineWidth(Line.getWidth())`; `Plane` carries no mutable width.
            roi = imp.roi                                      # :110
            if roi is not None and roi.is_line():              # :111
                imp.draw()                                     # :112

    def io(self):
        """io, Options.java:117-166 — `Edit ▸ Options ▸ Input/Output...`."""
        global dont_save_headers, dont_save_row_numbers, jfile_chooser_setting_changed

        from pyfiji.ij1 import analyzer, file_saver            # noqa: PLC0415

        gd = GenericDialog("I/O Options")                      # :118
        gd.add_numeric_field("JPEG quality (0-100):",
                             file_saver.get_jpeg_quality(), 0, 3, "")   # :119
        gd.add_numeric_field("GIF and PNG transparent index:",
                             prefs.get_transparent_index(), 0, 3, "")   # :120
        gd.add_string_field("File extension for tables (.csv, .tsv or .txt):",
                            prefs.get(prefs.RESULTS_EXTENSION), 4)      # :121
        gd.add_checkbox("Use JFileChooser to open/save",
                        prefs.bit(prefs.JFILE_CHOOSER_BIT))    # :122
        if not IJ.is_mac_osx():                                # :123
            gd.add_checkbox("Use_file chooser to import sequences",
                            prefs.bit(prefs.USE_FILE_CHOOSER_BIT))      # :124
        gd.add_checkbox("Save TIFF and raw in Intel byte order",
                        prefs.bit(prefs.INTEL_BYTE_ORDER_BIT))          # :125
        gd.add_checkbox("Skip dialog when opening .raw files",
                        _get_option_bit(prefs.OPTIONS2, SKIP_RAW_DIALOG_MASK))  # :126
        gd.set_insets(15, 20, 0)                               # :128
        gd.add_message("Results Table Options")                # :129
        gd.set_insets(3, 40, 0)                                # :130
        gd.add_checkbox("Copy_column headers",
                        _get_option_bit(prefs.OPTIONS, COPY_HEADERS_MASK))      # :131
        gd.set_insets(0, 40, 0)                                # :132
        gd.add_checkbox("Copy_row numbers",
                        not _get_option_bit(prefs.OPTIONS, NO_ROW_NUMBERS_MASK))  # :133
        gd.set_insets(0, 40, 0)                                # :134
        gd.add_checkbox("Save_column headers", not dont_save_headers)   # :135
        gd.set_insets(0, 40, 0)                                # :136
        gd.add_checkbox("Save_row numbers", not dont_save_row_numbers)  # :137
        gd.show_dialog()                                       # :139
        if gd.was_canceled:                                    # :140-141
            return

        quality = _java_int(gd.get_next_number())              # :142
        if quality < 0:                                        # :143
            quality = 0
        if quality > 100:                                      # :144
            quality = 100
        file_saver.set_jpeg_quality(quality)                   # :145
        transparent_index = _java_int(gd.get_next_number())    # :146
        prefs.set_transparent_index(transparent_index)         # :147
        extension = gd.get_next_string()                       # :148
        if not extension.startswith("."):                      # :149
            extension = "." + extension                        # :150
        prefs.set_string("options.ext", extension)             # :151
        use_jfc2 = prefs.bit(prefs.JFILE_CHOOSER_BIT)          # :152
        use_jfc = gd.get_next_boolean()                        # :153
        _set_option_bit(prefs.OPTIONS, prefs.JFILE_CHOOSER_BIT.mask, use_jfc)
        if use_jfc != use_jfc2:                                # :154
            jfile_chooser_setting_changed = True               # :155
        if not IJ.is_mac_osx():                                # :156-157
            _set_option_bit(prefs.OPTIONS2, prefs.USE_FILE_CHOOSER_BIT.mask,
                            gd.get_next_boolean())
        _set_option_bit(prefs.OPTIONS, prefs.INTEL_BYTE_ORDER_BIT.mask,
                        gd.get_next_boolean())                 # :158
        _set_option_bit(prefs.OPTIONS2, SKIP_RAW_DIALOG_MASK,
                        gd.get_next_boolean())                 # :159
        _set_option_bit(prefs.OPTIONS, COPY_HEADERS_MASK,
                        gd.get_next_boolean())                 # :160
        _set_option_bit(prefs.OPTIONS, NO_ROW_NUMBERS_MASK,
                        not gd.get_next_boolean())             # :161
        dont_save_headers = not gd.get_next_boolean()          # :162
        analyzer.get_results_table().save_column_headings(not dont_save_headers)  # :163
        dont_save_row_numbers = not gd.get_next_boolean()      # :164

    def conversions(self):
        """conversions, Options.java:169-197 — `Edit ▸ Options ▸ Conversions...`.

        Four checkboxes, and **the third one's label is computed from live state**: when the
        weights are not thirds the prompt carries them, so the row a user reads is
        *"Weighted RGB conversions (0.299,0.587,0.114)"*. That is a dialog whose width
        depends on a static, which matters to anything measuring geometry.

        **`weighted` is derived and compared with `==`** (`:171`). The tolerant version is
        directly beneath it, commented out, so somebody wrote it and did not use it — and
        the exact comparison is what `color_processor.weighted` reproduces.

        **The four `getNextBoolean` calls must stay in dialog order** (`:186-189`).
        `GenericDialog` hands the checkboxes back positionally, so reordering these four
        statements would silently swap two settings rather than fail.

        The two postludes at `:190-195` are the part that reaches other rows' arithmetic:
        ticking *Calibrate* forces *Scale when converting* on, and the weights are rewritten
        on the way out — see the module docstring for the asymmetry in the second one.
        """
        weights = color_processor.weighting_factors()          # :170
        weighted = color_processor.weighted()                  # :171
        gd = GenericDialog("Conversion Options")               # :173
        gd.add_checkbox("Scale when converting", get_do_scaling())        # :174
        gd.set_insets(0, 40, 0)                                # :175
        gd.add_checkbox("Calibrate", prefs.get(prefs.CALIBRATE_CONVERSIONS))   # :176
        prompt = "Weighted RGB conversions"                    # :177
        if weighted:                                           # :178-179
            # `IJ.d2s` at its default of two decimals, and it **pads**: 0.299 draws as
            # "0.30" and 1/3 as "0.33". Measured under `jjs` rather than reasoned from
            # "two decimals", which admits both spellings. The label is lossy on purpose
            # and the stored weights are not.
            prompt += (" (" + d2s(weights[0]) + "," + d2s(weights[1]) + ","
                       + d2s(weights[2]) + ")")
        gd.add_checkbox(prompt, weighted)                      # :180
        gd.add_checkbox("Full range 16-bit inversions",
                        prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS))     # :181
        gd.add_help(URL2 + "/docs/menus/edit.html#conversions")           # :182
        gd.show_dialog()                                       # :183
        if gd.was_canceled:                                    # :184-185
            return
        set_do_scaling(gd.get_next_boolean())                  # :186
        prefs.set(prefs.CALIBRATE_CONVERSIONS, gd.get_next_boolean())     # :187
        prefs.set(prefs.WEIGHTED_COLOR, gd.get_next_boolean())            # :188
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, gd.get_next_boolean())   # :189
        if prefs.get(prefs.CALIBRATE_CONVERSIONS):             # :190-191
            # A calibrated conversion scales unconditionally (`ImageConverter.java:99`
            # passes a literal `true`), so ij1 makes the checkbox agree with what will
            # happen rather than leaving it saying something false.
            set_do_scaling(True)
        if not prefs.get(prefs.WEIGHTED_COLOR):                # :192-193
            color_processor.set_weighting_factors(*color_processor.DEFAULT_WEIGHTS)
        elif prefs.get(prefs.WEIGHTED_COLOR) and not weighted:  # :194-195
            color_processor.set_weighting_factors(*color_processor.WEIGHTED_WEIGHTS)
        return                                                 # :196

    def dicom(self):
        """dicom, Options.java:204-222 — `Edit ▸ Options ▸ DICOM...`."""
        global open_dicoms_as_float

        gd = GenericDialog("DICOM Options")                    # :205
        gd.add_checkbox("Open as 32-bit float", open_dicoms_as_float)  # :206
        gd.add_checkbox("Ignore rescale slope",
                        _get_option_bit(prefs.OPTIONS2, IGNORE_RESCALE_SLOPE_MASK))  # :207
        gd.add_checkbox("Fixed Z slope and intercept",
                        _get_option_bit(prefs.OPTIONS2, FIXED_DICOM_SCALING_MASK))   # :208
        gd.add_message("Orthogonal views")                     # :209
        gd.set_insets(5, 40, 0)                                # :210
        gd.add_checkbox("Rotate YZ",
                        _get_option_bit(prefs.OPTIONS, ROTATE_YZ_MASK))  # :211
        gd.set_insets(0, 40, 0)                                # :212
        gd.add_checkbox("Flip XZ",
                        _get_option_bit(prefs.OPTIONS, FLIP_XZ_MASK))    # :213
        gd.show_dialog()                                       # :214
        if gd.was_canceled:                                    # :215-216
            return
        open_dicoms_as_float = gd.get_next_boolean()           # :217
        _set_option_bit(prefs.OPTIONS2, IGNORE_RESCALE_SLOPE_MASK,
                        gd.get_next_boolean())                 # :218
        _set_option_bit(prefs.OPTIONS2, FIXED_DICOM_SCALING_MASK,
                        gd.get_next_boolean())                 # :219
        _set_option_bit(prefs.OPTIONS, ROTATE_YZ_MASK,
                        gd.get_next_boolean())                 # :220
        _set_option_bit(prefs.OPTIONS, FLIP_XZ_MASK,
                        gd.get_next_boolean())                 # :221

    def fresh_start(self):
        """freshStart, Options.java:228-255 — `Edit ▸ Options ▸ Fresh Start`."""
        from pyfiji.ij1 import analyzer, commands, macro, roi_manager  # noqa: PLC0415
        from pyfiji.ij1.window_manager import WindowManager    # noqa: PLC0415

        options = macro.get_options()                          # :229
        keep_images = False                                    # :230
        keep_results = False                                   # :231
        keep_rois = False                                      # :232
        if options is not None:                                # :233
            options = options.lower()                          # :234
            keep_images = "images" in options                  # :235
            keep_results = "results" in options                # :236
            keep_rois = "rois" in options                      # :237
        if not keep_images:                                    # :239
            if not commands.close_all():                       # :240
                return                                         # :241
        if not keep_results:                                   # :243
            if not analyzer.reset_counter():                   # :244
                return                                         # :245
        if not keep_rois:                                      # :247
            rm = roi_manager.get_instance()                    # :248
            if rm is not None:                                 # :249
                rm.reset()                                     # :250
        if WindowManager.get_window("Log") is not None:        # :252
            IJ.log("\\Clear")                                  # :253
        prefs.set_black_background(True)                       # :254

    def reset(self):
        """reset, Options.java:258-261 — `Edit ▸ Options ▸ Reset... `."""
        global reset_preferences

        if IJ.show_message_with_cancel(                        # :259
                "Reset Preferences",
                "Preferences will be reset when ImageJ restarts."):
            reset_preferences = True                           # :260


#: All seven of `LABELS`.
MENU_ROWS = dict(LABELS)
MENU_COMMAND = Options
