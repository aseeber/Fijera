"""TRANSCRIPTION — `ij/macro/Functions.java`'s image, pixel, ROI, threshold, file I/O & `Overlay.*` built-ins.

Batch 6 (`B6-3`) extraction from `Functions.java` (and its collaborators `IJ.java`,
`ImagePlus.java`, `ImageProcessor.java`, `Overlay.java`, `Line.java`, `WildcardMatch.java`)
so `ij1/functions.py` stays small at the dispatchers.

Covers 27 built-in IDs across four bands (Batch 6 `B6-3` + Batch 15 `B15-3` + Batch 17 `B17-1`):
  * `PREDEFINED_FUNCTION`: `RESET_MIN_MAX`, `SET_MIN_MAX`, `SET_THRESHOLD`, `GET_THRESHOLD`,
    `MAKE_LINE`, `MAKE_OVAL`, `PUT_PIXEL`, `SET_PIXEL`, `SELECT_IMAGE`, `GET_STATISTICS`,
    `GET_PIXEL_SIZE`, `OPEN`, `CLOSE`, `SAVE_AS`, `SET_AUTO_THRESHOLD`,
    `GET_RAW_STATISTICS`, `MAKE_POLYGON`
  * `NUMERIC_FUNCTION`: `GET_WIDTH`, `GET_HEIGHT`, `NIMAGES`, `BIT_DEPTH`, `IS_OPEN`,
    `GET_SLICE_NUMBER`, `GET_VALUE`, `OVERLAY`
  * `STRING_FUNCTION`: `GET_TITLE`
  * `ARRAY_FUNCTION`: `GET_PROFILE`
"""
from __future__ import annotations

import math
import os

import numpy as np

from pyfiji.ij1 import java_math
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.variable import Variable


def _jint(v: float) -> int:
    """`(int)aDouble` — Java narrowing cast via `java_math.cast_int`."""
    return java_math.cast_int(v)


def _jround(v: float) -> int:
    """`(int)Math.round(aDouble)` — ties toward +infinity."""
    if math.isnan(v):
        return 0
    return java_math.cast_int(math.floor(v + 0.5))


def _boolean_arg(func) -> bool:
    """`Functions.getBooleanArg()`, `Functions.java:505-511`."""
    func.interp.get_left_paren()                                  # :506
    arg = func.interp.get_boolean_expression()                    # :507
    func.interp.check_boolean(arg)                                # :508
    func.interp.get_right_paren()                                 # :509
    return arg != 0.0                                             # :510


# ---------------------------------------------------------------------------
# Simple image / dimension / slice queries
# ---------------------------------------------------------------------------

def get_title(func) -> str:
    """`Functions.getStringFunction` `GET_TITLE` arm (`Functions.java:257`)."""
    func.interp.get_parens()                                      # :257
    return func.get_image().title                                 # :257


def get_width(func) -> float:
    """`Functions.getFunctionValue` `GET_WIDTH` arm (`Functions.java:207`)."""
    func.interp.get_parens()                                      # :207
    return float(func.get_image().width)                          # :207


def get_height(func) -> float:
    """`Functions.getFunctionValue` `GET_HEIGHT` arm (`Functions.java:208`)."""
    func.interp.get_parens()                                      # :208
    return float(func.get_image().height)                         # :208


def get_image_count(func) -> float:
    """`Functions.getImageCount()`, `Functions.java:1456-1459` (`nImages`)."""
    from pyfiji.ij1.window_manager import WindowManager

    func.interp.get_parens()                                      # :1457
    return float(WindowManager.get_image_count())                 # :1458


def get_slice_number(func) -> float:
    """`Functions.getFunctionValue` `GET_SLICE_NUMBER` arm (`Functions.java:231`)."""
    func.interp.get_parens()                                      # :231
    return float(func.get_image().current_slice)                  # :231


def bit_depth(func) -> float:
    """`Functions.getFunctionValue` `BIT_DEPTH` arm (`Functions.java:217`)."""
    func.interp.get_parens()                                      # :217
    return float(func.get_image().bit_depth())                    # :217


def get_threshold(func) -> None:
    """`Functions.getThreshold()`, `Functions.java:2043-2060`."""
    from pyfiji.ij1.image_plus import NO_THRESHOLD

    lower = func.get_first_variable()                             # :2044
    upper = func.get_last_variable()                              # :2045
    imp = func.get_image()                                        # :2046
    t1 = float(imp.min_threshold)                                 # :2048
    t2 = float(imp.max_threshold)                                 # :2049
    if t1 == NO_THRESHOLD:                                        # :2050
        t1 = -1.0                                                 # :2051
        t2 = -1.0                                                 # :2052
    else:                                                         # :2053
        cal = imp.calibration                                     # :2054
        t1 = float(cal.get_c_value(t1))                           # :2055
        t2 = float(cal.get_c_value(t2))                           # :2056
    lower.set_value(t1)                                           # :2058
    upper.set_value(t2)                                           # :2059


def get_pixel_size(func) -> None:
    """`Functions.getPixelSize()`, `Functions.java:2062-2076`."""
    unit = func.get_first_variable()                              # :2063
    width = func.get_next_variable()                              # :2064
    height = func.get_next_variable()                             # :2065
    depth = None                                                  # :2066
    if func.interp.next_token() == ord(','):                      # :2067
        depth = func.get_next_variable()                          # :2068
    func.interp.get_right_paren()                                 # :2069
    cal = func.get_image().calibration                            # :2070
    unit.set_string(cal.get_units())                              # :2071
    width.set_value(float(cal.pixel_width))                       # :2072
    height.set_value(float(cal.pixel_height))                     # :2073
    if depth is not None:                                         # :2074
        depth.set_value(float(cal.pixel_depth))                   # :2075


# ---------------------------------------------------------------------------
# `isOpen`, `selectImage`, `open`, `close`, `saveAs`
# ---------------------------------------------------------------------------

def _is_open_title(title: str) -> bool:
    """`Functions.isOpen(String)`, `Functions.java:2834-2846` & `WindowManager.java:534`."""
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.window_manager import WindowManager

    if WindowManager.get_window(title) is not None:               # :2835-2837
        return True
    if any(imp.title == title for imp in WindowManager.images):   # WindowManager.java:534
        return True
    if Interpreter.is_batch_mode() and Interpreter.imageTable is not None:  # :2838
        for imp in Interpreter.imageTable:                        # :2839-2843
            if imp is not None and imp.title == title:
                return True
    return False                                                  # :2845


def is_open(func) -> float:
    """`Functions.isOpen()`, `Functions.java:2821-2832`."""
    from pyfiji.ij1.window_manager import WindowManager

    func.interp.get_left_paren()                                  # :2822
    if func.is_string_arg():                                      # :2823
        title = func.get_string()                                 # :2824
        func.interp.get_right_paren()                             # :2825
        return 1.0 if _is_open_title(title) else 0.0              # :2826
    image_id = _jint(func.interp.get_expression())                # :2828
    func.interp.get_right_paren()                                 # :2829
    return 1.0 if WindowManager.get_image(image_id) is not None else 0.0  # :2830


def _select_window_manager_image(func, title: str) -> None:
    """`Functions.selectWindowManagerImage(String)`, `Functions.java:3263-3280`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    w_list = WindowManager.get_id_list()                          # :3266
    if w_list is not None:
        for wid in w_list:                                        # :3268-3276
            imp = WindowManager.get_image(wid)                    # :3269
            if imp is not None and imp.title == title:            # :3270-3271
                IJ.select_window(imp.id)                          # :3272
                return                                            # :3273
    func.interp.error(f"{title} not found")                       # :3279


def _select_image_by_title(func, title: str) -> None:
    """`Functions.selectImage(String)`, `Functions.java:3238-3257`."""
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.window_manager import WindowManager

    if Interpreter.is_batch_mode() and Interpreter.imageTable is not None:  # :3239-3240
        for imp in Interpreter.imageTable:                        # :3241-3252
            if imp is not None and imp.title == title:            # :3243-3244
                imp2 = WindowManager.current_image                # :3245
                if imp2 is not None and imp2 is not imp:          # :3246
                    imp2.save_roi()
                WindowManager.set_temp_current_image(imp)         # :3247
                Interpreter.activate_image(imp)                   # :3248
                return                                            # :3249
    _select_window_manager_image(func, title)                     # :3254 / :3256


def select_image(func) -> None:
    """`Functions.selectImage()`, `Functions.java:3220-3236`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    func.interp.get_left_paren()                                  # :3221
    if func.is_string_arg():                                      # :3222
        title = func.get_string()                                 # :3223
        if not _is_open_title(title):                             # :3224
            func.interp.error(f'"{title}" not found')             # :3225
        _select_image_by_title(func, title)                       # :3226
        func.interp.get_right_paren()                             # :3227
    else:
        image_id = _jint(func.interp.get_expression())            # :3229
        if WindowManager.get_image(image_id) is None:             # :3230
            func.interp.error(f"Image {image_id} not found")      # :3231
        IJ.select_window(image_id)                                # :3232
        func.interp.get_right_paren()                             # :3233
    func.reset_image()                                            # :3235


def open_(func) -> None:
    """`Functions.open()`, `Functions.java:3031-3074`."""
    from pyfiji.ij1 import open_dialog, opener
    from pyfiji.ij1.ij import IJ

    func.interp.get_left_paren()                                  # :3033
    if func.interp.next_token() == ord(')'):                      # :3034
        func.interp.get_right_paren()                             # :3035
        IJ._macro_running = True                                  # IJ.java:1957
        try:
            opener.open()                                         # :3036, IJ.open()
        finally:
            IJ._macro_running = False
    else:
        n = float("nan")                                          # :3038
        options = None                                            # :3039
        path = func.get_string()                                  # :3040
        if func.interp.next_token() == ord(','):                  # :3042
            func.interp.get_comma()                               # :3043
            if func.is_string_arg():                              # :3044
                options = func.get_string()                       # :3045
            else:
                n = func.interp.get_expression()                  # :3047
        func.interp.get_right_paren()                             # :3049
        if not math.isnan(n):                                     # :3050
            try:                                                  # :3051
                IJ.open(path, _jint(n))                           # :3052
            except NotTranscribed:
                raise
            except Exception as e:                                # :3053
                msg = str(e)                                      # :3054
                if msg and "canceled" not in msg:                 # :3055
                    func.interp.error(msg)                        # :3056
        elif path and os.path.isdir(path):                        # :3059
            from pyfiji.ij1.folder_opener import FolderOpener

            fo = FolderOpener()                                   # :3060
            if options is not None and "virtual" in options:      # :3061
                fo.open_as_virtual_stack = True                   # :3062
            fo.run(path)                                          # :3063-3064
        else:
            IJ._macro_running = True                              # IJ.java:1957
            try:
                opener.open(path)                                 # :3066, IJ.open(path)
            finally:
                IJ._macro_running = False
        if path:                                                  # :3068
            parent = os.path.dirname(path)
            name = os.path.basename(path)
            if parent:
                open_dialog.set_last_directory(parent + os.sep)   # :3069
            open_dialog.set_last_name(name)                       # :3070
    func.reset_image()                                            # :3073


def _wildcard_match(text: str, pattern: str, case_sensitive: bool = True) -> bool:
    """`ij.util.WildcardMatch.match(String, String)`, `WildcardMatch.java:106-199`."""
    if not case_sensitive:                                        # :109-112
        pattern = pattern.lower()
        text = text.lower()
    sc, mc_char, ec = '?', '*', '\\'
    preceded_by_mc = False
    offset = 0

    while True:                                                   # :115-141
        # `getNextSubString` (`:150-181`)
        esc_cnt = 0
        if pattern == "":
            ps = ""
        elif pattern[0] in (mc_char, sc):                         # :155
            if len(pattern) > 1 and pattern[0] != sc and pattern[1] == sc:
                preceded_by_mc = True                             # :157-159
            ps = pattern[0]
        else:
            chars = []
            i = 0
            is_escaped = False
            while i < len(pattern) and not (not is_escaped and pattern[i] in (mc_char, sc)):
                ch = pattern[i]
                if ch == ec:                                      # :165
                    is_escaped = not is_escaped
                    if not is_escaped:
                        chars.append(ch)
                    esc_cnt += 1
                elif ch in (mc_char, sc):                         # :171
                    is_escaped = False
                    chars.append(ch)
                else:
                    chars.append(ch)
                i += 1
            ps = "".join(chars)

        length = len(ps)
        pattern = pattern[length + esc_cnt:]                      # :118
        if length > 0 and ps[0] in (mc_char, sc) and esc_cnt == 0:  # :120
            offset = (1 << 31) - 1 if ps[0] == mc_char else 0     # :195-200
            if ps[0] == sc:                                       # :122
                text = text[1:]                                   # :123
            if pattern == "":                                     # :127
                return len(text) <= offset or preceded_by_mc      # :128
        else:
            idx = text.find(ps)                                   # :131
            if idx < 0 or (idx > offset and not preceded_by_mc):  # :132
                return False
            text = text[idx + length:]                            # :135
            preceded_by_mc = False                                # :136
        if pattern == "":                                         # :138
            return len(text) == 0                                 # :139


def _close_single_image(imp) -> None:
    """Close one `ImagePlus`, handling both windowed and batch-mode images (`:3299-3307`)."""
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.window_manager import WindowManager

    win = imp.get_window()                                        # :3299
    if win is not None:                                           # :3300
        imp.changes = False                                       # :3301
        win.close()                                               # :3302
    else:
        imp.save_roi()                                            # :3304
        WindowManager.set_temp_current_image(None)                # :3305
        Interpreter.remove_batch_mode_image(imp)                  # :3306


def close_(func) -> None:
    """`Functions.close()`, `Functions.java:3282-3442`."""
    from pyfiji.ij1 import executer
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import _to_lower_us
    from pyfiji.ij1.window_manager import WindowManager

    pattern = None                                                # :3283
    keep = False                                                  # :3284
    if func.interp.next_token() == ord('('):                      # :3286
        func.interp.get_left_paren()                              # :3287
        if func.interp.next_token() != ord(')'):                  # :3288
            pattern = func.get_string()                           # :3289
        if func.interp.next_token() == ord(','):                  # :3291
            func.interp.get_comma()                               # :3292
            keep = _to_lower_us(func.get_string()) == "keep"      # :3293
        func.interp.get_right_paren()                             # :3295

    if pattern is None:                                           # :3297
        imp = func.get_image()                                    # :3298
        _close_single_image(imp)                                  # :3299-3307
        func.reset_image()                                        # :3308
        return                                                    # :3309

    if pattern == "Results":                                      # :3313
        func.resultsPending = False                               # :3314
    others = pattern == "\\Others"                                # :3317-3318
    has_wildcard = "*" in pattern or "?" in pattern               # :3319
    if not others:                                                # :3320
        windows = WindowManager.get_all_non_image_windows()       # :3322
        text_exts = (".txt", ".ijm", ".js", ".java", ".py", ".bs", ".csv", ".tsv")
        is_text_pattern = any(pattern.endswith(ext) for ext in text_exts)
        if not has_wildcard or is_text_pattern:                   # :3329
            for win in windows:                                   # :3330-3375
                title = win.get_title() if hasattr(win, "get_title") else ""
                if title == "Results" and _wildcard_match(title, pattern, False):
                    executer.run("Clear Results")                 # :3366
                    win.close()
                elif _to_lower_us(pattern) == "roi manager" and _to_lower_us(title) == "roi manager":
                    win.close()
                elif _wildcard_match(title, pattern, False) and hasattr(win, "close"):
                    win.close()
            if func.unUpdatedTable is not None and pattern == func.unUpdatedTable.get_title():
                func.unUpdatedTable = None                        # :3376-3377

    front_imp = WindowManager.current_image                       # :3382
    ids = WindowManager.get_id_list()                             # :3383
    if ids is None:                                               # :3384
        func.reset_image()                                        # :3385
        return                                                    # :3386
    targets = []                                                  # :3388-3406
    for image_id in ids:
        imp = WindowManager.get_image(image_id)
        if imp is None:
            continue
        is_front = imp is front_imp
        is_changed = bool(imp.changes)
        matched = others or _wildcard_match(imp.title, pattern, False)
        kill = (not is_front and not (is_changed and keep)) if others else (matched and not (is_changed and keep))
        if kill:
            targets.append(imp)
    current_imp_closed = False                                    # :3407
    for imp in targets:                                           # :3408-3436
        _close_single_image(imp)                                  # :3421-3429
        imp.changes = False                                       # :3430
        imp.close()                                               # :3431
        if imp is front_imp:                                      # :3432
            current_imp_closed = True                             # :3433
    if (not current_imp_closed and front_imp is not None
            and WindowManager.get_image(front_imp.id) is not None):  # :3437
        IJ.select_window(front_imp.id)                            # :3438
    func.reset_image()                                            # :3440


def save_as(func) -> None:
    """`Functions.saveAs()`, `Functions.java:3583-3597` & `IJ.save`, `IJ.java:2048-2064`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    fmt = func.get_first_string()                                 # :3584
    path = None                                                   # :3585
    one_arg = False                                               # :3586
    if func.interp.next_token() == ord(','):                      # :3587
        path = func.get_last_string()                             # :3588
    else:
        func.interp.get_right_paren()                             # :3590
        one_arg = True                                            # :3591
    if one_arg and (os.sep in fmt or "/" in fmt):                 # :3593
        # `IJ.save(path)` (`IJ.java:2048-2064`)
        save_path = fmt
        imp2 = WindowManager.current_image                        # :2051
        dot = save_path.rfind(".")                                # :2052
        if dot == -1 and imp2 is not None:                        # :2053
            save_path = save_path + ".tif"                        # :2054
            dot = save_path.rfind(".")                            # :2055
        if dot != -1:                                             # :2057
            title = imp2.title if imp2 is not None else None      # :2058
            IJ.save_as(None, save_path[dot + 1:], save_path)      # :2059
            if title is not None:                                 # :2060
                imp2.set_title(title)                             # :2061
        else:
            IJ.error(
                f'The file path passed to IJ.save() method or save()\n'
                f'macro function is missing the required extension.\n \n"{save_path}"'
            )
    else:
        IJ.save_as(None, fmt, path)                               # :3596, IJ.saveAs(format, path)


# ---------------------------------------------------------------------------
# Display range & Thresholding
# ---------------------------------------------------------------------------

def set_min_and_max(func) -> None:
    """`Functions.setMinAndMax()`, `Functions.java:6027-6039`."""
    from pyfiji.ij1.ij import IJ

    lo = func.get_first_arg()                                     # :6028
    hi = func.get_next_arg()                                      # :6029
    channels = 7                                                  # :6030
    if func.interp.next_token() == ord(','):                      # :6031
        channels = _jint(func.get_last_arg())                     # :6032
        if func.get_image().bit_depth() != 24:                    # :6033
            func.interp.error("RGB image required")               # :6034
    else:
        func.interp.get_right_paren()                             # :6036
    IJ.set_min_and_max(func.get_image(), lo, hi, channels)        # :6037
    func.reset_image()                                            # :6038


def reset_min_and_max(func) -> None:
    """`Functions.doFunction` `RESET_MIN_MAX` arm (`Functions.java:103`, `IJ.java:1418-1427`)."""
    func.interp.get_parens()                                      # :103
    imp = func.get_image()                                        # IJ.java:1419
    imp.reset_display_range()                                     # IJ.java:1425
    imp.update_and_draw()                                         # IJ.java:1426
    func.reset_image()                                            # :103


def set_threshold(func) -> None:
    """`Functions.setThreshold()`, `Functions.java:3800-3811` & `IJ.setThreshold`, `IJ.java:1439-1489`."""
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.interpreter import _to_lower_us

    lower = func.get_first_arg()                                  # :3801
    upper = func.get_next_arg()                                   # :3802
    display_mode = None                                           # :3803
    if func.interp.next_token() == ord(','):                      # :3804
        func.interp.get_comma()                                   # :3805
        display_mode = func.get_string()                          # :3806
    func.interp.get_right_paren()                                 # :3808

    imp = func.get_image()                                        # IJ.java:1440
    cal = imp.calibration                                         # IJ.java:1453
    if display_mode is None or "raw" not in display_mode:         # IJ.java:1454
        lower = cal.get_raw_value(lower)                          # IJ.java:1455
        upper = cal.get_raw_value(upper)                          # IJ.java:1456
    mode = image_processor.RED_LUT                                # IJ.java:1473
    if display_mode is not None:                                  # IJ.java:1474
        dm = _to_lower_us(display_mode)                           # IJ.java:1475
        if "black" in dm:                                         # IJ.java:1476
            mode = image_processor.BLACK_AND_WHITE_LUT            # IJ.java:1477
        elif "over" in dm:                                        # IJ.java:1478
            mode = image_processor.OVER_UNDER_LUT                 # IJ.java:1479
        elif "no" in dm:                                          # IJ.java:1480
            mode = image_processor.NO_LUT_UPDATE                  # IJ.java:1481
    imp.set_threshold(lower, upper, mode)                         # IJ.java:1483
    if mode != image_processor.NO_LUT_UPDATE and imp.get_window() is not None:  # IJ.java:1484
        imp.update_and_draw()                                     # IJ.java:1486
    func.reset_image()                                            # :3810


def set_auto_threshold(func) -> None:
    """`Functions.setAutoThreshold()`, `Functions.java:3609-3632`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.image_plus import COLOR_RGB

    m_string = None                                               # :3610
    if func.interp.next_token() == ord('('):                      # :3611
        func.interp.get_left_paren()                              # :3612
        if func.is_string_arg():                                  # :3613
            m_string = func.get_string()                          # :3614
        func.interp.get_right_paren()                             # :3615
    imp = func.get_image()                                        # :3617
    if imp.image_type == COLOR_RGB:                               # :3619
        func.interp.error("Non-RGB image expected")               # :3620
    if m_string is not None:                                      # :3622
        try:
            imp.set_auto_threshold(m_string)                      # :3624
        except NotTranscribed:
            raise
        except Exception as exc:                                  # :3625
            func.interp.error(str(exc))                           # :3626
    else:
        IJ.set_auto_threshold(imp, None)                          # :3629 -> raises NotTranscribed
    imp.update_and_draw()                                         # :3630
    func.reset_image()                                            # :3631


# ---------------------------------------------------------------------------
# ROIs: `makeOval`, `makeLine`, `makePolygon`
# ---------------------------------------------------------------------------

def make_oval(func) -> None:
    """`Functions.makeOval()`, `Functions.java:865-875` & `IJ.makeOval`, `IJ.java:1330-1335`."""
    from pyfiji.ij1 import roi as roi_module

    imp = func.get_image()                                        # :866
    x = func.get_first_arg()                                      # :868
    y = func.get_next_arg()                                       # :868
    w = func.get_next_arg()                                       # :868
    h = func.get_last_arg()                                       # :868
    if w <= 0 or h < 0:                                           # IJ.java:1331
        imp.delete_roi()                                          # IJ.java:1332
    else:
        r = roi_module.of_doubles(x, y, w, h)                     # OvalRoi.java:19-22
        r.type = roi_module.OVAL
        imp.set_roi(r)                                            # IJ.java:1334
    func.reset_image()                                            # :872
    func.shiftKeyDown = func.altKeyDown = False                   # :873


def _new_line_roi(x1d: float, y1d: float, x2d: float, y2d: float):
    """`new Line(double, double, double, double)`, `Line.java:33-42, :350-364`."""
    from pyfiji.ij1 import line as line_module
    from pyfiji.ij1 import roi as roi_module

    bx = min(x1d, x2d)                                            # Line.java:355
    by = min(y1d, y2d)                                            # Line.java:356
    bw = abs(x2d - x1d)                                           # Line.java:357
    bh = abs(y2d - y1d)                                           # Line.java:358
    ix, iy, iw, ih = roi_module.int_bounds(bx, by, bw, bh, True)  # Line.java:359
    r = roi_module.Roi(
        ix, iy, iw, ih,
        type=roi_module.LINE,                                     # Line.java:35
        bounds=(float(x1d), float(y1d), float(x2d), float(y2d)),  # Line.java:363
    )
    lw = line_module.get_width()                                  # Line.java:37
    if lw > 1:
        r.update_wide_line(float(lw))                             # Line.java:38
    return r


def make_line(func) -> None:
    """`Functions.makeLine()`, `Functions.java:819-849`."""
    from pyfiji.ij1 import roi as roi_module

    x1d = func.get_first_arg()                                    # :820
    y1d = func.get_next_arg()                                     # :821
    x2d = func.get_next_arg()                                     # :822
    func.interp.get_comma()                                       # :823
    y2d = func.interp.get_expression()                            # :824
    func.interp.get_token()                                       # :825
    if func.interp.token == ord(')'):                             # :826
        func.get_image().set_roi(_new_line_roi(x1d, y1d, x2d, y2d))  # :827
    else:
        xs = [_jround(x1d), _jround(x2d)]                         # :829-831
        ys = [_jround(y1d), _jround(y2d)]
        while func.interp.token == ord(','):                      # :832
            x = _jround(func.interp.get_expression())             # :833
            if len(xs) == 2 and func.interp.next_token() == ord(')'):  # :834
                func.interp.get_right_paren()                     # :835
                line_roi = _new_line_roi(x1d, y1d, x2d, y2d)      # :836
                line_roi.update_wide_line(float(x))               # :837
                func.get_image().set_roi(line_roi)                # :838
                return                                            # :839
            func.interp.get_comma()                               # :841
            y = _jround(func.interp.get_expression())             # :842
            xs.append(x)                                          # :843
            ys.append(y)
            func.interp.get_token()                               # :844
        r = roi_module.polygon_roi_from_points(                   # :846
            xs, ys, roi_module.POLYLINE, sub_pixel=False)
        func.get_image().set_roi(r)
    func.reset_image()                                            # :848


def make_polygon(func) -> None:
    """`Functions.makePolygon()`, `Functions.java:4310-4332`."""
    from pyfiji.ij1 import roi as roi_module

    xs = [_jround(func.get_first_arg())]                          # :4312
    ys = [_jround(func.get_next_arg())]                           # :4312
    func.interp.get_token()                                       # :4313
    while func.interp.token == ord(','):                          # :4314
        x = _jround(func.interp.get_expression())                 # :4315
        func.interp.get_comma()                                   # :4316
        y = _jround(func.interp.get_expression())                 # :4317
        xs.append(x)                                              # :4318
        ys.append(y)
        func.interp.get_token()                                   # :4319
    if len(xs) < 3:                                               # :4321
        func.interp.error("Fewer than 3 points")                  # :4322
    imp = func.get_image()                                        # :4323
    r = roi_module.polygon_roi_from_points(                       # :4326
        xs, ys, roi_module.POLYGON, sub_pixel=False)
    imp.set_roi(r)
    func.reset_image()                                            # :4330
    func.shiftKeyDown = func.altKeyDown = False                   # :4331


# ---------------------------------------------------------------------------
# Pixels & Statistics: `setPixel`/`putPixel`, `getValue`, `getStatistics`/`getRawStatistics`
# ---------------------------------------------------------------------------

def set_pixel(func) -> None:
    """`Functions.setPixel()`, `Functions.java:944-966` (`SET_PIXEL` & `PUT_PIXEL`)."""
    from pyfiji.ij1 import image_plus

    func.interp.get_left_paren()                                  # :945
    a1 = _jint(func.interp.get_expression())                      # :946
    func.interp.get_comma()                                       # :947
    a2 = func.interp.get_expression()                             # :948
    func.interp.get_token()                                       # :949
    plane = func._get_plane()                                     # :950
    pixels = plane.pixels
    height, width = pixels.shape[0], pixels.shape[1]
    img_type = plane.image_type

    if func.interp.token == ord(','):                             # :951
        a3 = func.interp.get_expression()                         # :952
        func.interp.get_right_paren()                             # :953
        y = _jint(a2)
        if 0 <= a1 < width and 0 <= y < height:
            if img_type == image_plus.GRAY32:                     # :954-955
                pixels[y, a1] = np.float32(a3)
            elif img_type == image_plus.COLOR_RGB:                # :957, ColorProcessor:378
                pixels[y, a1] = np.uint32(_jint(a3) & 0xFFFFFFFF)
            elif img_type == image_plus.GRAY16:                   # :957, ShortProcessor:360
                v = _jint(a3)
                pixels[y, a1] = 65535 if v > 65535 else (0 if v < 0 else v)
            else:                                                 # :957, ByteProcessor:375
                v = _jint(a3)
                pixels[y, a1] = 255 if v > 255 else (0 if v < 0 else v)
    else:
        if func.interp.token != ord(')'):                         # :959
            func.interp.error("')' expected")
        if 0 <= a1 < width * height:
            flat = pixels.reshape(-1)
            if img_type == image_plus.COLOR_RGB:                # :960-961, ColorProcessor:313
                flat[a1] = np.uint32(_jint(a2) & 0xFFFFFFFF)
            elif img_type == image_plus.GRAY32:                   # :963
                flat[a1] = np.float32(a2)
            elif img_type == image_plus.GRAY16:                   # :963, ShortProcessor:323
                flat[a1] = np.uint16(_jint(float(np.float32(a2))) & 0xFFFF)
            else:                                                 # :963, ByteProcessor:278
                flat[a1] = np.uint8(_jint(float(np.float32(a2))) & 0xFF)
    func.updateNeeded = True                                      # :965


def _get_pixel_value(plane, x: int, y: int) -> float:
    """`ImageProcessor.getPixelValue(int, int)` across all four processor types."""
    from pyfiji.ij1 import color_processor, image_plus

    pixels = plane.pixels
    height, width = pixels.shape[0], pixels.shape[1]
    if x < 0 or x >= width or y < 0 or y >= height:
        return float("nan")
    img_type = plane.image_type
    if img_type == image_plus.GRAY32:                             # FloatProcessor.java:395
        return float(pixels[y, x])
    if img_type == image_plus.COLOR_RGB:                          # ColorProcessor.java:402-412
        c = int(pixels[y, x])
        r = (c & 0xFF0000) >> 16
        g = (c & 0xFF00) >> 8
        b = c & 0xFF
        rw, gw, bw = color_processor.weighting_factors()
        return float(r * rw + g * gw + b * bw)
    raw = int(pixels[y, x])
    if plane.c_table is not None:                                 # Byte/ShortProcessor cTable
        return float(plane.c_table[raw])
    return float(raw)


def _get_edge_value(plane, x: int, y: int) -> float:
    """`ImageProcessor.getEdgeValue(int, int)`, `ImageProcessor.java:2088-2094`."""
    height, width = plane.pixels.shape[0], plane.pixels.shape[1]
    if x <= 0:                                                    # :2089
        x = 0
    if x >= width:                                                # :2090
        x = width - 1
    if y <= 0:                                                    # :2091
        y = 0
    if y >= height:                                               # :2092
        y = height - 1
    return _get_pixel_value(plane, x, y)                          # :2093


def _get_interpolated_value(plane, x: float, y: float) -> float:
    """`ImageProcessor.getInterpolatedValue(double, double)`, `ImageProcessor.java:2005-2086`."""
    height, width = plane.pixels.shape[0], plane.pixels.shape[1]
    is_edge = x < 0.0 or x >= width - 1.0 or y < 0.0 or y >= height - 1.0  # :2008
    if is_edge and (x < -1.0 or x >= width or y < -1.0 or y >= height):    # :2009
        return 0.0                                                # :2010
    xbase = _jint(x)                                              # :2014 / :2073
    ybase = _jint(y)                                              # :2015 / :2074
    xf = max(0.0, x - xbase)                                      # :2016-2018
    yf = max(0.0, y - ybase)                                      # :2017-2019
    sample = _get_edge_value if is_edge else _get_pixel_value     # :2012 / :2020-2023
    ll = sample(plane, xbase, ybase)
    lr = sample(plane, xbase + 1, ybase)
    ur = sample(plane, xbase + 1, ybase + 1)
    ul = sample(plane, xbase, ybase + 1)
    upper_avg = ul + xf * (ur - ul)                               # :2024
    lower_avg = ll + xf * (lr - ll)                               # :2025
    return lower_avg + yf * (upper_avg - lower_avg)               # :2026


def _ij_get_value(imp, measurement: str) -> float:
    """`IJ.getValue(ImagePlus, String)`, `IJ.java:699-725`."""
    from pyfiji.ij1 import analyzer as analyzer_module
    from pyfiji.ij1 import measurements as meas
    from pyfiji.ij1.results_table import ResultsTable

    options = ""                                                  # :700
    index = measurement.find(" ")                                 # :701
    if index > 0:                                                 # :702
        if index < len(measurement) - 1:                          # :703
            options = measurement[index + 1:]                     # :704
        measurement = measurement[:index]                         # :705
    m_flags = meas.ALL_STATS + meas.SLICE                         # :707
    if "limit" in options:                                        # :708
        m_flags += meas.LIMIT                                     # :709
    saved_cal = None                                              # :710
    if "raw" in options:                                          # :711
        saved_cal = imp.calibration                               # :712
        imp.set_calibration(None)                                 # :713
    rt = ResultsTable()                                           # :715
    try:
        anz = analyzer_module.Analyzer(imp, m_flags, rt)          # :716
        anz.measure()                                             # :717
        try:
            return float(rt.get_value(measurement, 0))            # :720
        except Exception:                                         # noqa: BLE001, :721
            return float("nan")                                   # :718
    finally:
        if saved_cal is not None:                                 # :722
            imp.set_calibration(saved_cal)                        # :723


def _size_in_bytes(imp) -> float:
    """`ImagePlus.getSizeInBytes()`, `ImagePlus.java:1226-1235`."""
    from pyfiji.ij1 import image_plus

    size = float(imp.width * imp.height * imp.stack_size())       # :1227
    t = imp.image_type                                            # :1228
    if t == image_plus.GRAY16:                                    # :1230
        size *= 2.0
    elif t in (image_plus.GRAY32, image_plus.COLOR_RGB):          # :1231-1232
        size *= 4.0
    return size                                                   # :1234


def _rgb_packed_24(rgb: tuple[int, int, int]) -> float:
    return float(((rgb[0] & 0xFF) << 16) | ((rgb[1] & 0xFF) << 8) | (rgb[2] & 0xFF))


def _color_value(color: tuple[int, int, int]) -> float:
    """`Functions.getColorValue(Color)`, `Functions.java:5316-5326`."""
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image                             # :5317
    if imp is None or imp.bit_depth() == 24:                      # :5318
        return _rgb_packed_24(color)                              # :5319
    if imp.image_type == image_plus.GRAY8:
        r, g, b = color
        return float(int((r + g + b) / 3.0))
    raise NotTranscribed(
        "Functions.getColorValue on 16/32-bit images (Functions.java:5320-5325) — "
        "requires ImageProcessor.setColor(Color) + drawDot on a 1x1 crop"
    )


def get_value(func) -> float:
    """`Functions.getValue()`, `Functions.java:5236-5314`."""
    from pyfiji.ij1 import analyzer as analyzer_module
    from pyfiji.ij1 import fonts, results_table, rotator, toolbar
    from pyfiji.ij1.interpreter import Interpreter

    func.interp.get_left_paren()                                  # :5237
    if not func.is_string_arg():                                  # :5238
        x = func.interp.get_expression()                          # :5239
        y = func.get_last_arg()                                   # :5240
        plane = func._get_plane()                                 # :5244
        ix, iy = _jint(x), _jint(y)                               # :5241-5242
        if x == ix and y == iy:                                   # :5243
            return _get_pixel_value(plane, ix, iy)                # :5244
        return _get_interpolated_value(plane, x, y)               # :5246

    key = func.get_string()                                       # :5248
    func.interp.get_right_paren()                                 # :5249
    if key == "image.size":                                       # :5250
        return _size_in_bytes(func.get_image())                   # :5251
    if key == "rgb.foreground":                                   # :5252
        return _rgb_packed_24(toolbar.get_foreground_color())     # :5253
    if key == "rgb.background":                                   # :5254
        return _rgb_packed_24(toolbar.get_background_color())     # :5255
    if "foreground" in key:                                       # :5256
        val = toolbar.FOREGROUND_VALUE                            # :5257
        if math.isnan(val):                                       # :5258
            return _color_value(toolbar.get_foreground_color())   # :5259
        return float(val)                                         # :5261
    if "background" in key:                                       # :5262
        val = toolbar.BACKGROUND_VALUE                            # :5263
        if math.isnan(val):                                       # :5264
            return _color_value(toolbar.get_background_color())   # :5265
        return float(val)                                         # :5267
    if key == "font.size":                                        # :5268
        func.reset_image()                                        # :5269
        _, _, size = func._apply_font()                           # :5270-5271
        return float(size)                                        # :5272
    if key == "font.height":                                      # :5273
        func.reset_image()                                        # :5274
        family, _, size = func._apply_font()                      # :5275-5276
        return float(fonts.java_font_metrics(size, family)[3])    # :5277
    if key == "selection.size":                                   # :5278
        imp = func.get_image()                                    # :5279
        roi = imp.roi                                             # :5280
        return 0.0 if roi is None else float(roi.size())          # :5281-5284
    if key == "selection.width":                                  # :5285
        imp = func.get_image()                                    # :5286
        roi = imp.roi                                             # :5287
        if roi is None:                                           # :5288
            func.interp.error("No selection")                     # :5289
        return float(roi.stroke_width)                            # :5290
    if key == "results.count":                                    # :5291
        rt = analyzer_module.get_results_table()                  # :5292
        return float(rt.size()) if rt is not None else 0.0        # :5293
    if key == "rotation.angle":                                   # :5294
        return float(rotator.Rotator.get_angle())                 # :5295
    if key == "hashCode":                                         # :5296
        return float(id(func.interp))                             # :5297
    if key == "instance":                                         # :5298
        inst = Interpreter.get_instance()                         # :5299
        return float(id(inst)) if inst is not None else 0.0       # :5300
    if key == "done":                                             # :5301
        return 1.0 if func.interp.done else 0.0                   # :5302
    if key.startswith("Length") or any(
        key.startswith(h) for h in results_table.DEFAULT_HEADINGS
    ):                                                            # :5303-5310
        return _ij_get_value(func.get_image(), key)
    func.interp.error("Invalid key")                              # :5311
    return 0.0                                                    # :5312


def get_statistics(func, calibrated: bool) -> None:
    """`Functions.getStatistics(boolean)`, `Functions.java:3837-3906`."""
    from pyfiji.ij1 import (
        image_plus,
        image_processor,
        image_statistics,
        line as line_module,
        measurements as meas,
        plugin_filter_runner,
        roi as roi_module,
    )
    from pyfiji.ij1.profile_plot import ProfilePlot

    count_var = func.get_first_variable()                         # :3838
    mean_var = min_var = max_var = std_var = hist_var = None      # :3839
    params = meas.AREA + meas.MEAN + meas.MIN_MAX                 # :3840
    func.interp.get_token()                                       # :3841
    arg = 1                                                       # :3842
    while func.interp.token == ord(','):                          # :3843
        arg += 1                                                  # :3844
        if arg == 2:                                              # :3846
            mean_var = func.get_variable()
        elif arg == 3:                                            # :3847
            min_var = func.get_variable()
        elif arg == 4:                                            # :3848
            max_var = func.get_variable()
        elif arg == 5:                                            # :3849
            std_var = func.get_variable()
            params += meas.STD_DEV
        elif arg == 6:                                            # :3850
            hist_var = func.get_array_variable()
        else:
            func.interp.error("')' expected")                     # :3851
        func.interp.get_token()                                   # :3853
    if func.interp.token != ord(')'):                             # :3855
        func.interp.error("')' expected")

    imp = func.get_image()                                        # :3856
    cal = imp.calibration if calibrated else None                 # :3857
    plane = imp.processor()                                       # :3858
    roi = imp.roi                                                 # :3860
    line_width = line_module.get_width()                          # :3861
    if roi is not None and roi.is_line() and line_width > 1:      # :3862
        if roi.type == roi_module.LINE:                           # :3864
            area_roi = roi_module.convert_line_to_area(roi)
            rect = area_roi.bounds_rect() if area_roi is not None else None
            mask = roi_module.get_mask(area_roi) if area_roi is not None else None
            stats = image_statistics.get_statistics(plane, params, cal, rect, mask)
        else:
            from pyfiji.ij1.straightener import Straightener

            ip2 = Straightener().straighten_line(imp, line_width)  # :3871
            stats = image_statistics.get_statistics(ip2, params, cal)  # :3872
    elif roi is not None and roi.is_line():                       # :3874
        values = ProfilePlot(imp).get_profile()                   # :3875-3876
        arr = np.asarray(values, dtype=np.float32).reshape(1, len(values))
        ip2 = image_processor.Plane(arr, image_plus.GRAY32)       # :3877
        rect = None
        if roi.type == roi_module.LINE:                           # :3878-3882
            x1d, y1d, x2d, y2d = roi_module.line_ends(roi)
            x1, y1, x2, y2 = int(x1d), int(y1d), int(x2d), int(y2d)
            if (y1 == y2 or x1 == x2) and x1 == x1d and y1 == y1d and x2 == x2d and y2 == y2d:
                rect = (0, 0, len(values) - 1, 1)
        stats = image_statistics.get_statistics(ip2, params, cal, rect=rect)  # :3883
    else:
        rect = roi.bounds_rect() if (roi is not None and roi.is_area()) else None  # :3885
        mask = plugin_filter_runner.mask_of(imp)                  # :3885
        stats = image_statistics.get_statistics(plane, params, cal, rect, mask)  # :3886

    if calibrated:                                                # :3888
        count_var.set_value(float(stats.area))                    # :3889
    else:
        count_var.set_value(float(stats.pixel_count))             # :3891
    if mean_var is not None:                                      # :3892
        mean_var.set_value(float(stats.mean))
    if min_var is not None:                                       # :3893
        min_var.set_value(float(stats.min))
    if max_var is not None:                                       # :3894
        max_var.set_value(float(stats.max))
    if std_var is not None:                                       # :3895
        std_var.set_value(float(stats.std_dev))
    if hist_var is not None:                                      # :3896
        is_16bit = (
            not calibrated
            and imp.image_type == image_plus.GRAY16
            and stats.histogram16 is not None
        )                                                         # :3897
        histogram = stats.histogram16 if is_16bit else stats.histogram  # :3898
        hmax = _jint(stats.max) if is_16bit else 255              # :3901
        arr_vars = [Variable(0, float(histogram[i]), None) for i in range(hmax + 1)]  # :3900-3903
        hist_var.set_array(arr_vars)                              # :3904


def _get_irregular_profile(roi, plane) -> list[float]:
    """`ProfilePlot.getIrregularProfile(Roi, ImageProcessor, Calibration)`, `ProfilePlot.java:249-295`.

    Walks a single-pixel-wide `POLYLINE` or `FREELINE` at 0.01-pixel increments and
    emits a sample whenever Euclidean distance from `(lastx, lasty)` reaches
    `1.0 - inc / 2.0` (`0.995`), using `PlotWindow.interpolate` to pick between
    bilinear `_get_interpolated_value` and nearest-pixel `_get_pixel_value`.
    """
    from pyfiji.ij1 import plot_window

    interpolate = plot_window.interpolate                         # :250
    xpoints, ypoints = roi.float_polygon()                        # :252
    n = len(xpoints)                                              # :253
    if n == 0:
        return []
    values: list[float] = []                                      # :256
    inc = 0.01                                                    # :258
    lastx = 0.0                                                   # :260
    lasty = 0.0                                                   # :260
    x2 = float(xpoints[0])                                        # :260
    y2 = float(ypoints[0])                                        # :260
    for i in range(1, n):                                         # :262
        x1 = x2                                                   # :263
        y1 = y2                                                   # :263
        x = x1                                                    # :264
        y = y1                                                    # :264
        x2 = float(xpoints[i])                                    # :265
        y2 = float(ypoints[i])                                    # :265
        dx = x2 - x1                                              # :266
        dy = y2 - y1                                              # :267
        distance = math.hypot(dx, dy)                             # :268
        if distance != 0.0:
            xinc = dx * inc / distance                            # :269
            yinc = dy * inc / distance                            # :270
        else:
            xinc = float("nan")
            yinc = float("nan")
        n2 = _jint(distance / inc)                                # :272
        if n == 2:                                                # :273
            n2 += 1
        while True:                                               # :274-289 do..while
            dx2 = x - lastx                                       # :275
            dy2 = y - lasty                                       # :276
            distance2 = math.hypot(dx2, dy2)                      # :277
            if distance2 >= 1.0 - inc / 2.0:                      # :279
                if interpolate:                                   # :280
                    value = _get_interpolated_value(plane, x, y)  # :281
                else:
                    value = _get_pixel_value(                     # :283
                        plane, _jround(x), _jround(y)
                    )
                values.append(float(value))                       # :284
                lastx = x                                         # :285
                lasty = y                                         # :285
            x += xinc                                             # :287
            y += yinc                                             # :288
            n2 -= 1                                               # :289
            if n2 <= 0:
                break
    return values                                                 # :291-294


def get_profile(func):
    """`Functions.getProfile()`, `Functions.java:1505-1517`.

    Returns the 1D numeric macro array (`list[Variable]`) of intensities along a
    line ROI (`LINE`, `POLYLINE`, `FREELINE`) or averaged across a `RECTANGLE` ROI
    via `ProfilePlot`. Errors with `"Selection required"` when no ROI is active, and
    sets `interp.done = True` returning `None` when `ProfilePlot` produces no array.
    """
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.profile_plot import ProfilePlot

    func.interp.get_parens()                                      # :1506
    imp = func.get_image()                                        # :1507
    roi = imp.roi                                                 # :1508
    if roi is None:                                               # :1508
        func.interp.error("Selection required")                   # :1509
    if (
        roi.type in (roi_module.POLYLINE, roi_module.FREELINE)
        and _jround(roi.stroke_width) <= 1
    ):                                                            # ProfilePlot.java:74-77
        array = _get_irregular_profile(roi, imp.processor())
    else:
        pp = ProfilePlot(imp, IJ.alt_key_down())                  # :1510
        array = pp.get_profile()                                  # :1511
    if array is None:                                             # :1512
        func.interp.done = True                                   # :1513
        return None                                               # :1514
    return [Variable(0, float(v), None) for v in array]           # :1516


# ---------------------------------------------------------------------------
# `Overlay.*`, `Functions.java:6752-7220`
# ---------------------------------------------------------------------------

OVERLAY_MEMBERS = (
    "show", "hide", "selectable", "remove", "clear", "size", "getSize", "hidden",
    "drawLabels", "useNamesAsLabels", "addSelection", "addRoi", "setPosition",
    "setFillColor", "indexAt", "getType", "copy", "paste", "pasteAndMerge", "update",
    "removeSelection", "removeRoi", "removeRois",
    "activateSelection", "activateSelectionAndWait", "activateRoi",
    "moveSelection", "measure", "fill", "flatten",
    "setLabelFontSize", "setLabelColor", "setStrokeColor", "setStrokeWidth",
    "getBounds",
)

OVERLAY_MEMBERS_ABSENT = (
    "lineTo", "moveTo", "drawLine", "drawRect", "drawEllipse", "drawString",
    "add", "cropAndSave", "xor",
)


def _overlay_add_selection(func, imp, overlay) -> float:
    """`Functions.overlayAddSelection(ImagePlus, Overlay)`, `Functions.java:6990-7030`."""
    from pyfiji.ij1 import colors, overlay_labels

    stroke_color = None                                           # :6991
    stroke_width = float("nan")                                   # :6992
    fill_color = None                                             # :6993
    if func.interp.next_token() == ord('('):                      # :6994
        func.interp.get_left_paren()                              # :6995
        if func.is_string_arg():                                  # :6996
            stroke_color = func.get_string()                      # :6997
            if func.interp.next_token() == ord(','):              # :6998
                func.interp.get_comma()                           # :6999
                stroke_width = func.interp.get_expression()       # :7000
                if func.interp.next_token() == ord(','):          # :7001
                    func.interp.get_comma()                       # :7002
                    fill_color = func.get_string()                # :7003
        func.interp.get_right_paren()                             # :7007
    roi = imp.roi                                                 # :7009
    if roi is None:                                               # :7010
        func.interp.error("No selection")                         # :7011
    if func.offscreenOverlay is not None:                         # :7012
        imp.set_overlay(func.offscreenOverlay)                    # :7013
        func.offscreenOverlay = None                              # :7014
        overlay = imp.overlay                                     # :7015
    if overlay is None:                                           # :7017
        overlay = overlay_labels.create_overlay()                 # :7018
    if stroke_color is not None and stroke_color != "":           # :7019
        roi.set_fill_color(None)                                  # :7020
        roi.stroke_color = colors.decode(stroke_color, (0, 0, 0))  # :7021
    if not math.isnan(stroke_width):                              # :7023
        roi.set_stroke_width(stroke_width)                        # :7024
    if fill_color is not None and fill_color != "":               # :7025
        roi.set_fill_color(colors.decode(fill_color, (0, 0, 0)))  # :7026
    overlay.add(roi)                                              # :7027
    imp.set_overlay(overlay)                                      # :7028
    return float("nan")                                           # :7029


def _overlay_set_position(func, overlay) -> float:
    """`Functions.overlaySetPosition(Overlay)`, `Functions.java:7032-7055`."""
    n = _jint(func.get_first_arg())                               # :7035
    c = z = t = 0
    if func.interp.next_token() == ord(','):                      # :7036
        nargs = 3                                                 # :7037
        c = n                                                     # :7038
        z = _jint(func.get_next_arg())                            # :7039
        t = _jint(func.get_last_arg())                            # :7040
    else:
        nargs = 1                                                 # :7034
        func.interp.get_right_paren()                             # :7042
    if overlay is None:                                           # :7043
        overlay = func.offscreenOverlay                           # :7044
    if overlay is None:                                           # :7045
        func.interp.error("No overlay")                           # :7046
    if len(overlay) == 0:                                         # :7047-7048
        return float("nan")
    if nargs == 1:                                                # :7050
        overlay[-1].set_position(n)                               # :7051
    else:                                                         # :7052
        overlay[-1].set_position(c, z, t)                         # :7053
    return float("nan")                                           # :7054


def _overlay_activate_selection(func, imp, overlay) -> float:
    """`Functions.activateSelection(ImagePlus, Overlay, boolean)`, `Functions.java:6939-6971`."""
    from pyfiji.ij1.interpreter import Interpreter

    index = _jint(func.get_arg())                                 # :6940
    func.check_index(index, 0, len(overlay) - 1)                  # :6942
    roi = overlay[index]                                          # :6943
    if roi is None:                                               # :6944
        return float("nan")
    if imp.stack_size() > 1:                                      # :6946
        if imp.is_hyperstack() and roi.hyperstack_position:       # :6947
            c = roi.channel if roi.channel > 0 else imp.position[0]
            z = roi.slice if roi.slice > 0 else imp.position[1]
            t = roi.frame if roi.frame > 0 else imp.position[2]
            imp.set_position(c, z, t)                             # :6954
        elif roi.position > 0:                                    # :6955
            imp.set_slice(roi.position)                           # :6956
    imp.set_roi(roi, not Interpreter.is_batch_mode())             # :6967
    return float("nan")                                           # :6970


def do_overlay(func) -> float:
    """`Functions.overlay()`, `Functions.java:6752-6937`."""
    from pyfiji.ij1 import analyzer as analyzer_module
    from pyfiji.ij1 import macro_constants as mc
    from pyfiji.ij1 import overlay as overlay_module
    from pyfiji.ij1 import overlay_commands
    from pyfiji.ij1.results_table import ResultsTable

    func.interp.get_token()                                       # :6753
    if func.interp.token != ord('.'):                             # :6754
        func.interp.error("'.' expected")                         # :6755
    func.interp.get_token()                                       # :6756
    if func.interp.token not in (
        mc.WORD, mc.ARRAY_FUNCTION, mc.PREDEFINED_FUNCTION, mc.USER_FUNCTION
    ):                                                            # :6757-6758
        func.interp.error("Function name expected")               # :6759
    name = func.interp.tokenString                                # :6760
    imp = func.get_image()                                        # :6761

    if name in ("lineTo", "moveTo", "drawLine", "drawRect", "drawEllipse", "drawString", "add"):
        raise NotTranscribed(
            f"Overlay.{name} (Functions.java:6762-6775) — ShapeRoi/GeneralPath "
            f"drawing recording is not transcribed"
        )
    if name == "show":                                            # :6776
        func.interp.get_parens()                                  # :7182
        if func.offscreenOverlay is not None:                     # :7184
            imp.set_overlay(func.offscreenOverlay)                # :7185
            func.offscreenOverlay = None                          # :7186
        else:
            imp.set_hide_overlay(False)                           # :7188
        return float("nan")
    if name == "hide":                                            # :6778
        func.interp.get_parens()                                  # :7193
        imp.set_hide_overlay(True)                                # :7194
        return float("nan")
    if name == "selectable":                                      # :6780
        selectable = _boolean_arg(func)                           # :7199
        overlay = imp.overlay                                     # :7200
        if overlay is not None:                                   # :7201
            overlay.selectable(selectable)                        # :7202
        return float("nan")                                       # :7203
    if name == "remove":                                          # :6782
        func.interp.get_parens()                                  # :7207
        imp.set_overlay(None)                                     # :7208
        func.offscreenOverlay = None                              # :7209
        return float("nan")
    if name == "clear":                                           # :6784
        func.interp.get_parens()                                  # :7214
        func.offscreenOverlay = None                              # :7215
        if imp.overlay is not None:                               # :7217
            imp.overlay.clear()                                   # :7218
        return float("nan")
    if name == "paste":                                           # :6786
        func.interp.get_parens()                                  # :6787
        if func.overlayClipboard is None:                         # :6788
            func.interp.error("Overlay clipboard empty")          # :6789
        imp.set_overlay(overlay_module.duplicate(func.overlayClipboard))  # :6790
        return float("nan")
    if name == "pasteAndMerge":                                   # :6792
        return float("nan")                                       # :6793
    if name == "drawLabels":                                      # :6794
        draw_labels = _boolean_arg(func)                          # :6795
        func.overlayDrawLabels = draw_labels                      # :6795
        overlay = imp.overlay                                     # :6796
        if overlay is not None:                                   # :6797
            overlay.draw_labels(draw_labels)                      # :6798
            imp.draw()                                            # :6799
        return float("nan")                                       # :6801
    if name == "useNamesAsLabels":                                # :6802
        use_names = _boolean_arg(func)                            # :6803
        overlay = imp.overlay                                     # :6804
        if overlay is not None:                                   # :6805
            overlay.draw_names(use_names)                         # :6806
            imp.draw()                                            # :6807
        return float("nan")                                       # :6809

    overlay = imp.overlay                                         # :6811
    size = len(overlay) if overlay is not None else 0             # :6812
    if overlay is None and name == "size":                        # :6813
        func.interp.get_parens()                                  # :6814
        return 0.0                                                # :6815
    if name == "hidden":                                          # :6816
        return 1.0 if (overlay is not None and imp.get_hide_overlay()) else 0.0  # :6817
    if name in ("addSelection", "addRoi"):                        # :6818
        return _overlay_add_selection(func, imp, overlay)         # :6819
    if name == "setPosition":                                     # :6820
        return _overlay_set_position(func, overlay)               # :6822
    if name == "setFillColor":                                    # :6823
        func.interp.get_left_paren()                              # :7058
        color = func.get_color()                                  # :7059
        func.interp.get_right_paren()                             # :7060
        target = overlay if overlay is not None else func.offscreenOverlay  # :7061-7062
        if target is None:                                        # :7063
            func.interp.error("No overlay")                       # :7064
        if len(target) > 0:                                       # :7065
            target[-1].set_fill_color(color)                      # :7067
        return float("nan")
    if name == "indexAt":                                         # :6825
        x = _jint(func.get_first_arg())                           # :6826
        y = _jint(func.get_last_arg())                            # :6827
        if overlay is None:                                       # :6828
            return -1.0
        for i in range(len(overlay) - 1, -1, -1):                 # Overlay.java:128-131
            r = overlay[i]
            if r is not None and r.contains(x, y):
                return float(i)
        return -1.0
    if name == "getType":                                         # :6829
        index = _jint(func.get_arg())                             # :6830
        if overlay is None or index == -1:                        # :6831
            return -1.0
        func.check_index(index, 0, size - 1)                      # :6832
        return float(overlay[index].type)                         # :6833

    if overlay is None:                                           # :6835
        func.interp.error("No overlay")                           # :6836
    if name in ("size", "getSize"):                               # :6837
        func.interp.get_parens()                                  # :6838
        return float(size)                                        # :6839
    if name == "copy":                                            # :6840
        func.interp.get_parens()                                  # :6841
        func.overlayClipboard = overlay_module.duplicate(overlay)  # :6842
        return float("nan")
    if name == "update":                                          # :6844
        index = _jint(func.get_arg())                             # :6845
        func.check_index(index, 0, size - 1)                      # :6846
        overlay.set(imp.roi, index)                               # :6847
        return float("nan")
    if name in ("removeSelection", "removeRoi"):                  # :6849
        index = _jint(func.get_arg())                             # :6850
        func.check_index(index, 0, size - 1)                      # :6851
        overlay.pop(index)                                        # :6852
        imp.draw()                                                # :6853
        return float("nan")
    if name in ("activateSelection", "activateSelectionAndWait", "activateRoi"):  # :6855
        return _overlay_activate_selection(func, imp, overlay)    # :6857
    if name == "moveSelection":                                   # :6858
        index = _jint(func.get_first_arg())                       # :6859
        x = _jint(func.get_next_arg())                            # :6860
        y = _jint(func.get_last_arg())                            # :6861
        func.check_index(index, 0, size - 1)                      # :6862
        overlay[index].set_location(x, y)                         # :6863-6864
        imp.draw()                                                # :6865
        return float("nan")
    if name == "measure":                                         # :6867
        rt = ResultsTable()                                       # Overlay.java:205
        rt.show_row_numbers(True)                                 # Overlay.java:206
        anz = analyzer_module.Analyzer(imp, None, rt)             # Overlay.java:207
        for r in list(overlay):                                   # Overlay.java:208-212
            imp.set_roi(r)
            anz.measure()
        imp.delete_roi()                                          # Overlay.java:213
        analyzer_module.set_results_table(rt)                     # :6870
        return float("nan")
    if name == "fill":                                            # :6873
        func.interp.get_left_paren()                              # :6874
        foreground = func.get_color()                             # :6875
        background = None                                         # :6876
        if func.interp.next_token() != ord(')'):                  # :6877
            func.interp.get_comma()                               # :6878
            background = func.get_color()                         # :6879
        func.interp.get_right_paren()                             # :6881
        overlay.fill(imp, foreground, background)                 # :6882
        return float("nan")                                       # :6883
    if name == "flatten":                                         # :6884
        overlay_commands.flatten()                                # :6885
        return float("nan")
    if name == "setLabelFontSize":                                # :6887
        font_size = _jint(func.get_first_arg())                   # :6888
        options = None                                            # :6889
        if func.interp.next_token() != ord(')'):                  # :6890
            options = func.get_last_string()                      # :6891
        else:
            func.interp.get_right_paren()                         # :6893
        overlay.set_label_font_size(font_size, options)           # :6894
        return float("nan")                                       # :6895
    if name == "setLabelColor":                                   # :6896
        func.interp.get_left_paren()                              # :6897
        color = func.get_color()                                  # :6898
        if func.interp.next_token() == ord(','):                  # :6899
            func.interp.get_comma()                               # :6900
            func.get_color()                                      # :6901
            overlay.draw_backgrounds(True)                        # :6902
        func.interp.get_right_paren()                             # :6904
        overlay.set_label_color(color)                            # :6905
        overlay.draw_labels(True)                                 # :6906
        return float("nan")                                       # :6907
    if name == "setStrokeColor":                                  # :6908
        func.interp.get_left_paren()                              # :6909
        color = func.get_color()                                  # :6910
        func.interp.get_right_paren()                             # :6911
        for r in overlay:                                         # Overlay.java:170-173
            r.stroke_color = color
        return float("nan")
    if name == "setStrokeWidth":                                  # :6914
        width = func.get_arg()                                    # :6915
        for r in overlay:                                         # Overlay.java:176-179
            r.set_stroke_width(width)
        return float("nan")
    if name == "removeRois":                                      # :6917
        overlay_module.remove_named(overlay, func.get_string_arg())  # :6918
        return float("nan")
    if name == "getBounds":                                       # :6920
        index = _jint(func.get_first_arg())                       # :6974
        x_var = func.get_next_variable()                          # :6975
        y_var = func.get_next_variable()                          # :6976
        w_var = func.get_next_variable()                          # :6977
        h_var = func.get_last_variable()                          # :6978
        func.check_index(index, 0, size - 1)
        r = overlay[index]                                        # :6979
        if r is not None:                                         # :6980
            bx, by, bw, bh = r.float_bounds()                     # :6982
            x_var.set_value(float(bx))                            # :6983
            y_var.set_value(float(by))                            # :6984
            w_var.set_value(float(bw))                            # :6985
            h_var.set_value(float(bh))                            # :6986
        return float("nan")
    if name == "cropAndSave":                                     # :6922
        raise NotTranscribed(
            "Overlay.cropAndSave (Functions.java:6922-6925, ImagePlus.java:2628-2645) "
            "— ImagePlus.crop(Roi[]) and ImagePlus.cropAndSave are not transcribed"
        )
    if name == "xor":                                             # :6926
        arg = func.get_first_array()                              # :6927
        func.interp.get_right_paren()                             # :6928
        indexes = [_jint(v) for v in arg]                         # :6929-6931
        imp.set_roi(overlay.xor(indexes))                         # :6932
        return float("nan")                                       # :6933
    func.interp.error("Unrecognized function name")               # :6935
    return float("nan")
