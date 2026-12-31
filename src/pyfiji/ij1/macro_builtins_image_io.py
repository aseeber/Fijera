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


def _raise_if_aborted() -> None:
    """The unwind `Macro.abort()` makes on the macro thread, `Macro.java:71-78`.

    `IJ.open(path)` runs `Opener.open` with `macroInterpreter` null, so an
    `IJ.error("Opener", ...)` there (`Opener.java:168`, `IJ.java:852-853`) aborts as
    `RuntimeException("Macro canceled")` — **not** `Interpreter.error`: no
    `Macro Error ... in line N`, and `Interpreter.wasError()` stays false. `macro.abort`
    only sets the flag in PyFiji, so the built-in reads it back and throws here.
    `IJ.last_error_message` is left as `IJ.error` stored it (`IJ.java:844`), and a
    redirected error to an `"Open"` title never sets the flag (`IJ.java:845-848`).
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.interpreter import MacroCanceled

    if macro.aborted():
        raise MacroCanceled()


def open_(func) -> None:
    """`Functions.open()`, `Functions.java:3031-3074`."""
    from pyfiji.ij1 import macro, open_dialog, opener
    from pyfiji.ij1.ij import IJ

    func.interp.get_left_paren()                                  # :3033
    if func.interp.next_token() == ord(')'):                      # :3034
        func.interp.get_right_paren()                             # :3035
        macro.reset_abort()
        IJ._macro_running = True                                  # IJ.java:1957
        try:
            opener.open()                                         # :3036, IJ.open()
        finally:
            IJ._macro_running = False
        _raise_if_aborted()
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
            macro.reset_abort()
            IJ._macro_running = True                              # IJ.java:1957
            try:
                opener.open(path)                                 # :3066, IJ.open(path)
            finally:
                IJ._macro_running = False
            _raise_if_aborted()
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


def _ij_save(save_path: str) -> None:
    """`IJ.save(String)`, `IJ.java:2048-2064`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    imp2 = WindowManager.current_image                            # :2051
    dot = save_path.rfind(".")                                    # :2052
    if dot == -1 and imp2 is not None:                            # :2053
        save_path = save_path + ".tif"                            # :2054
        dot = save_path.rfind(".")                                # :2055
    if dot != -1:                                                 # :2057
        title = imp2.title if imp2 is not None else None          # :2058
        IJ.save_as(None, save_path[dot + 1:], save_path)          # :2059
        if title is not None:                                     # :2060
            imp2.set_title(title)                                 # :2061
    else:
        IJ.error(
            f'The file path passed to IJ.save() method or save()\n'
            f'macro function is missing the required extension.\n \n"{save_path}"'
        )


def save_(func) -> None:
    """`Functions.doFunction` `SAVE` arm (`Functions.java:165`): `IJ.save(getStringArg())`."""
    _ij_save(func.get_string_arg())                               # :165


def save_as(func) -> None:
    """`Functions.saveAs()`, `Functions.java:3583-3597` & `IJ.save`, `IJ.java:2048-2064`."""
    from pyfiji.ij1.ij import IJ

    fmt = func.get_first_string()                                 # :3584
    path = None                                                   # :3585
    one_arg = False                                               # :3586
    if func.interp.next_token() == ord(','):                      # :3587
        path = func.get_last_string()                             # :3588
    else:
        func.interp.get_right_paren()                             # :3590
        one_arg = True                                            # :3591
    if one_arg and (os.sep in fmt or "/" in fmt):                 # :3593
        _ij_save(fmt)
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
    from pyfiji.ij1 import line as line_module, roi as roi_module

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
        if a1 < 0 or a1 >= width * height:
            raise IndexError(f"Index {a1} out of bounds for length {width * height}")
        flat = pixels.flat
        if img_type == image_plus.COLOR_RGB:                      # :960-961, ColorProcessor:313
            flat[a1] = np.uint32(_jint(a2) & 0xFFFFFFFF)
        elif img_type == image_plus.GRAY32:                       # :963
            flat[a1] = np.float32(a2)
        elif img_type == image_plus.GRAY16:                       # :963, ShortProcessor:323
            flat[a1] = np.uint16(_jint(float(np.float32(a2))) & 0xFFFF)
        else:                                                     # :963, ByteProcessor:278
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
    from pyfiji.ij1 import analyzer as analyzer_module, measurements as meas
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
        except Exception:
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
    from pyfiji.ij1 import image_plus, image_processor
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image                             # :5317
    if imp is None or imp.bit_depth() == 24:                      # :5318
        return _rgb_packed_24(color)                              # :5319
    if imp.image_type == image_plus.GRAY8 and imp.processor().palette is None:
        r, g, b = color
        return float(int((r + g + b) / 3.0))
    val = image_processor.color_value(imp.processor(), color)     # :5323-5325
    return float(val)


def get_value(func) -> float:
    """`Functions.getValue()`, `Functions.java:5236-5314`."""
    from pyfiji.ij1 import analyzer as analyzer_module, fonts, results_table, rotator, toolbar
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
    "moveTo", "lineTo", "drawLine", "drawRect", "drawEllipse", "drawString",
    "add", "cropAndSave", "xor",
)

OVERLAY_MEMBERS_ABSENT = ()


def _overlay_add_roi(func, imp, roi) -> None:
    """`Functions.addRoi(ImagePlus, Roi)`, `Functions.java:7168-7179`."""
    from pyfiji.ij1 import overlay as overlay_module

    overlay = imp.overlay                                         # :7169
    if overlay is None:                                           # :7170
        if func.offscreenOverlay is None:                         # :7171
            func.offscreenOverlay = overlay_module.Overlay()      # :7172
        overlay = func.offscreenOverlay                           # :7173
    if func.globalColor is not None:                              # :7175
        roi.stroke_color = func.globalColor                       # :7176
    roi.set_stroke_width(max(func.globalLineWidth, 1))            # :7177
    overlay.add(roi)                                              # :7178


def _add_drawing_to_overlay(func, imp) -> None:
    """`Functions.addDrawingToOverlay(ImagePlus)`, `Functions.java:7160-7166`."""
    from pyfiji.ij1 import shape_roi

    path = getattr(func, "overlayPath", None)
    if path is None:                                              # :7161
        return                                                    # :7162
    roi = shape_roi.new(path)                                     # :7163
    func.overlayPath = None                                       # :7164
    _overlay_add_roi(func, imp, roi)                              # :7165


def _overlay_move_to(func) -> float:
    """`Functions.overlayMoveTo()`, `Functions.java:7071-7081`."""
    from pyfiji.ij1 import shape_roi

    path = getattr(func, "overlayPath", None)
    if path is None:                                              # :7072
        path = shape_roi.Path()                                   # :7073
        func.overlayPath = path
    func.interp.get_left_paren()                                  # :7074
    x = shape_roi.f32(func.interp.get_expression())               # :7075
    func.interp.get_comma()                                       # :7076
    y = shape_roi.f32(func.interp.get_expression())               # :7077
    func.interp.get_right_paren()                                 # :7078
    path.move_to(x, y)                                            # :7079
    return float("nan")                                           # :7080


def _overlay_line_to(func) -> float:
    """`Functions.overlayLineTo()`, `Functions.java:7083-7095`."""
    from pyfiji.ij1 import shape_roi

    path = getattr(func, "overlayPath", None)
    if path is None:                                              # :7084
        path = shape_roi.Path()                                   # :7085
        path.move_to(0, 0)                                        # :7086
        func.overlayPath = path
    func.interp.get_left_paren()                                  # :7088
    x = shape_roi.f32(func.interp.get_expression())               # :7089
    func.interp.get_comma()                                       # :7090
    y = shape_roi.f32(func.interp.get_expression())               # :7091
    func.interp.get_right_paren()                                 # :7092
    path.line_to(x, y)                                            # :7093
    return float("nan")                                           # :7094


def _overlay_draw_line(func) -> float:
    """`Functions.overlayDrawLine()`, `Functions.java:7097-7111`."""
    from pyfiji.ij1 import shape_roi

    path = getattr(func, "overlayPath", None)
    if path is None:                                              # :7098
        path = shape_roi.Path()
        func.overlayPath = path
    func.interp.get_left_paren()                                  # :7099
    x1 = shape_roi.f32(func.interp.get_expression())              # :7100
    func.interp.get_comma()                                       # :7101
    y1 = shape_roi.f32(func.interp.get_expression())              # :7102
    func.interp.get_comma()                                       # :7103
    x2 = shape_roi.f32(func.interp.get_expression())              # :7104
    func.interp.get_comma()                                       # :7105
    y2 = shape_roi.f32(func.interp.get_expression())              # :7106
    func.interp.get_right_paren()                                 # :7107
    path.move_to(x1, y1)                                          # :7108
    path.line_to(x2, y2)                                          # :7109
    return float("nan")                                           # :7110


def _overlay_draw_rect_or_ellipse(func, imp, ellipse: bool) -> float:
    """`Functions.overlayDrawRectOrEllipse(ImagePlus, boolean)`, `Functions.java:7113-7127`."""
    from pyfiji.ij1 import shape_roi

    _add_drawing_to_overlay(func, imp)                            # :7114
    x = shape_roi.f32(_jround(func.get_first_arg()))              # :7115
    y = shape_roi.f32(_jround(func.get_next_arg()))               # :7116
    w = shape_roi.f32(_jround(func.get_next_arg()))               # :7117
    h = shape_roi.f32(_jround(func.get_last_arg()))               # :7118
    path = shape_roi.Path()
    if ellipse:                                                   # :7120-7121
        if w >= 0.0 and h >= 0.0:
            ctrl = 0.5522847498307933
            pcv = 0.5 + ctrl * 0.5
            ncv = 0.5 - ctrl * 0.5
            path.move_to(x + w, y + 0.5 * h)
            path.curve_to(x + w, y + pcv * h, x + pcv * w, y + h, x + 0.5 * w, y + h)
            path.curve_to(x + ncv * w, y + h, x, y + pcv * h, x, y + 0.5 * h)
            path.curve_to(x, y + ncv * h, x + ncv * w, y, x + 0.5 * w, y)
            path.curve_to(x + pcv * w, y, x + w, y + ncv * h, x + w, y + 0.5 * h)
            path.close_path()
    elif w > 0.0 and h > 0.0:                                     # :7123
        path.move_to(x, y)
        path.line_to(x + w, y)
        path.line_to(x + w, y + h)
        path.line_to(x, y + h)
        path.close_path()
    roi = shape_roi.new(path)                                     # :7124
    _overlay_add_roi(func, imp, roi)                              # :7125
    return float("nan")                                           # :7126


def _overlay_draw_string(func, imp) -> float:
    """`Functions.overlayDrawString(ImagePlus)`, `Functions.java:7129-7152`."""
    from pyfiji.ij1 import roi as roi_module, roi_decoder, text_roi
    from pyfiji.ij1.functions import _FONT_STYLES

    _add_drawing_to_overlay(func, imp)                            # :7130
    text = func.get_first_string()                                # :7131
    x = _jint(func.get_next_arg())                                # :7132
    y = _jint(func.get_next_arg())                                # :7133
    angle = 0.0                                                   # :7134
    if func.interp.next_token() == ord(','):                      # :7135
        angle = func.get_last_arg()                               # :7136
    else:
        func.interp.get_right_paren()                             # :7138
    font = func.font                                              # :7139
    null_font = font is None                                      # :7140
    if null_font:                                                 # :7141
        family, style_str, size = "SansSerif", "PLAIN", 12        # :7142
    else:
        family, style_idx, size = font
        style_str = _FONT_STYLES[style_idx]
    just = func.justification if 0 <= func.justification <= text_roi.RIGHT else text_roi.LEFT
    box = text_roi.box_from_baseline(
        x, y, text, size, style=style_str, family=family, justification=just,
    )                                                             # :7143
    anti_alias = text_roi.is_antialiased()                        # TextRoi.java:108
    if not null_font and not func.antialiasedText:                # :7144
        anti_alias = False                                        # :7145
    if angle != 0.0:                                              # TextRoi.java:706
        anti_alias = True                                         # TextRoi.java:707
    roi = roi_module.Roi(
        *box,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text=text,
        text_font=(family, style_str, size),
        justification=just,                                       # :7147
        anti_alias=anti_alias,
        angle=float(angle),                                       # :7146
    )
    if func.nonScalableText:                                      # :7148
        roi.set_non_scalable(True)                                # :7149
    _overlay_add_roi(func, imp, roi)                              # :7150
    return float("nan")                                           # :7151


def _ij_pad(n: int, digits: int) -> str:
    """`IJ.pad(int, int)`, `IJ.java:1053-1059`."""
    s = str(n)                                                    # IJ.java:1054
    while len(s) < digits:                                        # IJ.java:1055
        s = "0" + s                                               # IJ.java:1056
    return s                                                      # IJ.java:1058


def _overlay_crop_and_save(func, imp, overlay) -> float:
    """`Functions.overlay` `cropAndSave` (`Functions.java:6922-6925`, `ImagePlus.java:2593-2645`)."""
    from pyfiji.ij1 import image_stack, roi as roi_module
    from pyfiji.ij1.ij import IJ

    rois = list(overlay)                                          # :6923
    directory = func.get_first_string()                           # :6924
    fmt = func.get_last_string()                                  # :6924

    crop_imps = []                                                # ImagePlus.java:2595
    for i, crop_roi in enumerate(rois):                           # ImagePlus.java:2596
        name = crop_roi.name                                      # ImagePlus.java:2598
        if imp.stack_size() > 1:                                  # ImagePlus.java:2599
            imp.set_slice(crop_roi.position)                      # ImagePlus.java:2600-2601
        imp.set_roi(crop_roi)                                     # ImagePlus.java:2603
        cropped = imp.crop_options("slice")                       # ImagePlus.java:2604, :2620
        if crop_roi.type != roi_module.RECTANGLE:                 # ImagePlus.java:2605
            crop_roi2 = crop_roi.clone()                          # ImagePlus.java:2606
            crop_roi2.set_location(0, 0)                          # ImagePlus.java:2607
            cropped.set_roi(crop_roi2)                            # ImagePlus.java:2608
        name2 = f"{_ij_pad(i + 1, 3)}_{imp.title}"                # ImagePlus.java:2610
        cropped.set_title(name if name is not None else name2)    # ImagePlus.java:2611
        cropped.set_overlay(None)                                 # ImagePlus.java:2612
        crop_imps.append(cropped)                                 # ImagePlus.java:2613

    fmt_str = fmt if fmt is not None else ""                      # ImagePlus.java:2630
    if "show" in fmt_str:                                         # ImagePlus.java:2631
        if crop_imps:
            w = max(c.width for c in crop_imps)                   # ImageStack.java:664-669
            h = max(c.height for c in crop_imps)
            stack = image_stack.Stack(w, h, None)                 # ImageStack.java:670-671
            for c_imp in crop_imps:                               # ImageStack.java:672-674
                stack.add_slice_processor(c_imp.processor())
            depth = crop_imps[0].bit_depth()                      # ImageStack.java:675
            if depth in (16, 32):                                 # ImageStack.java:676-679
                stack.dmin, stack.dmax = image_stack.DOUBLE_MAX, 0.0
            image_stack.image_of(f"CROPPED_{imp.title}", stack).show()  # ImagePlus.java:2633
        return float("nan")                                       # ImagePlus.java:2634

    file_format = "tif"                                           # ImagePlus.java:2636
    if "png" in fmt_str:                                          # ImagePlus.java:2637
        file_format = "png"
    if "jpg" in fmt_str:                                          # ImagePlus.java:2638
        file_format = "jpg"
    base_dir = directory if directory is not None else ""
    for i, c_imp in enumerate(crop_imps):                         # ImagePlus.java:2639
        bx, by, _, _ = rois[i].bounds_rect()                      # ImagePlus.java:2640
        title = f"{_ij_pad(bx, 4)}-{_ij_pad(by, 4)}"              # ImagePlus.java:2641
        out_path = os.path.join(base_dir, f"{title}.{file_format}")  # ImagePlus.java:2642
        IJ.save_as(c_imp, file_format, out_path)                  # ImagePlus.java:2643
    return float("nan")                                           # :6925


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
    from pyfiji.ij1 import (
        analyzer as analyzer_module,
        macro_constants as mc,
        overlay as overlay_module,
        overlay_commands,
    )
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

    if name == "lineTo":                                          # :6762
        return _overlay_line_to(func)                             # :6763
    if name == "moveTo":                                          # :6764
        return _overlay_move_to(func)                             # :6765
    if name == "drawLine":                                        # :6766
        return _overlay_draw_line(func)                           # :6767
    if name == "drawRect":                                        # :6768
        return _overlay_draw_rect_or_ellipse(func, imp, False)    # :6769
    if name == "drawEllipse":                                     # :6770
        return _overlay_draw_rect_or_ellipse(func, imp, True)     # :6771
    if name == "drawString":                                      # :6772
        return _overlay_draw_string(func, imp)                    # :6773
    if name == "add":                                             # :6774
        func.interp.get_parens()                                  # :7155
        _add_drawing_to_overlay(func, imp)                        # :7156
        return float("nan")                                       # :7157
    if name == "show":                                            # :6776
        func.interp.get_parens()                                  # :7182
        _add_drawing_to_overlay(func, imp)                        # :7183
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
        _add_drawing_to_overlay(func, imp)                        # :6821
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
        return _overlay_crop_and_save(func, imp, overlay)         # :6923-6925
    if name == "xor":                                             # :6926
        arg = func.get_first_array()                              # :6927
        func.interp.get_right_paren()                             # :6928
        indexes = [_jint(v) for v in arg]                         # :6929-6931
        imp.set_roi(overlay.xor(indexes))                         # :6932
        return float("nan")                                       # :6933
    func.interp.error("Unrecognized function name")               # :6935
    return float("nan")


# ---------------------------------------------------------------------------
# Batch 26 (`B26-3`): Core image, selection, calibration, calculator & drawing
# ---------------------------------------------------------------------------

def get_image_id(func) -> float:
    """`Functions.getFunctionValue` `GET_ID` arm (`Functions.java:216`)."""
    func.interp.get_parens()                                      # :216
    return float(func.get_image().id)                             # :216


def selection_type(func) -> float:
    """`Functions.getSelectionType()`, `Functions.java:1802-1812`."""
    from pyfiji.ij1.window_manager import WindowManager

    func.interp.get_parens()                                      # :1803
    if WindowManager.get_image_count() == 0:                      # :1805
        return -1.0                                               # :1806
    imp = func.get_image()                                        # :1807
    r = imp.roi                                                   # :1808
    if r is not None:                                             # :1809
        return float(r.type)                                      # :1810
    return -1.0                                                   # :1811


def is_active(func) -> float:
    """`Functions.isActive()`, `Functions.java:2812-2819`."""
    from pyfiji.ij1.window_manager import WindowManager

    image_id = _jint(func.get_arg())                              # :2813
    imp = WindowManager.current_image                             # :2814
    if imp is None or imp.id != image_id:                         # :2815
        return 0.0                                                # :2816
    return 1.0                                                    # :2818


def selection_contains(func) -> float:
    """`Functions.selectionContains()`, `Functions.java:7690-7698`."""
    x = _jround(func.get_first_arg())                             # :7691
    y = _jround(func.get_last_arg())                              # :7692
    imp = func.get_image()                                        # :7693
    r = imp.roi                                                   # :7694
    if r is None:                                                 # :7695
        func.interp.error("Selection required")                   # :7696
    return 1.0 if r.contains(x, y) else 0.0                       # :7697


def selection_name(func) -> str:
    """`Functions.selectionName()`, `Functions.java:4492-4500`."""
    func.interp.get_parens()
    r = func.get_image().roi                                      # :4493
    name = None                                                   # :4494
    if r is None:                                                 # :4495
        func.interp.error("No selection")                         # :4496
    else:
        name = r.name                                             # :4498
    return name if name is not None else ""                       # :4499


def set_selection_name(func) -> None:
    """`Functions.setSelectionName()`, `Functions.java:4484-4490`."""
    r = func.get_image().roi                                      # :4485
    if r is None:                                                 # :4486
        func.interp.error("No selection")                         # :4487
    else:
        r.name = func.get_string_arg()                            # :4489


def set_selection_location(func) -> None:
    """`Functions.setSelectionLocation()`, `Functions.java:4851-4860`."""
    x = _jround(func.get_first_arg())                             # :4852
    y = _jround(func.get_last_arg())                              # :4853
    imp = func.get_image()                                        # :4854
    r = imp.roi                                                   # :4855
    if r is None:                                                 # :4856
        func.interp.error("Selection required")                   # :4857
    r.set_location(x, y)                                          # :4858
    imp.draw()                                                    # :4859


def get_metadata(func) -> str:
    """`Functions.getMetadata()`, `Functions.java:4257-4274`."""
    from pyfiji.ij1.interpreter import _to_lower_us

    imp = func.get_image()                                        # :4259
    if (func.interp.next_token() == ord('(')
            and func.interp.next_next_token() != ord(')')):       # :4260
        kind = _to_lower_us(func.get_string_arg())                # :4261
    else:
        func.interp.get_parens()                                  # :4263
        kind = "label" if imp.stack_size() > 1 else "info"        # :4264
    if "info" in kind:                                            # :4267
        raw = imp.get_property("Info")                            # :4268
        metadata = raw if isinstance(raw, str) else None
    else:
        metadata = imp.slice_label(imp.current_slice)             # :4270
    return metadata if metadata is not None else ""               # :4271-4273


def set_metadata(func) -> None:
    """`Functions.setMetadata()`, `Functions.java:4228-4255`."""
    from pyfiji.ij1.interpreter import Interpreter

    metadata = None                                               # :4229
    arg1 = func.get_first_string()                                # :4230
    if func.interp.next_token() == ord(','):                      # :4231
        metadata = func.get_last_string()                         # :4232
    else:
        func.interp.get_right_paren()                             # :4234
    imp = func.get_image()                                        # :4235
    is_info = False                                               # :4236
    if metadata is None:                                          # :4237
        metadata = arg1                                           # :4238
        if imp.stack_size() == 1:                                 # :4239
            is_info = True                                        # :4240
        if metadata.startswith("Info:"):                          # :4241
            metadata = metadata[5:]                               # :4242
            is_info = True                                        # :4243
    else:
        is_info = arg1.startswith("info") or arg1.startswith("Info")  # :4246
    if metadata is not None and len(metadata) == 0:               # :4247
        metadata = None                                           # :4248
    if is_info:                                                   # :4249
        imp.set_property("Info", metadata)                        # :4250
    else:
        imp.set_slice_label(metadata, imp.current_slice)          # :4252
        if not Interpreter.is_batch_mode():                       # :4253
            imp.repaint_window()


def reset_threshold(func) -> None:
    """`Functions.doFunction` `RESET_THRESHOLD` (`Functions.java:104`, `IJ.java:1560-1571`)."""
    from pyfiji.ij1 import threshold_adjuster

    func.interp.get_parens()                                      # :104
    imp = func.get_image()                                        # IJ.java:1561
    imp.reset_threshold()                                         # IJ.java:1567
    imp.update_and_draw()                                         # IJ.java:1569
    threshold_adjuster.update()                                   # IJ.java:1570
    func.reset_image()                                            # :104


def invert_(func) -> None:
    """`MacroConstants.INVERT` (`MacroConstants.java:28`): invert the active image or ROI."""
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.image_plus import GRAY16

    func.interp.get_parens()
    imp = func.get_image()
    plane = imp.processor()
    rect = imp.roi.bounds_rect() if imp.roi is not None else None
    out = image_processor.invert(plane, rect)
    imp.plane()[...] = out.pixels
    if plane.image_type == GRAY16 and out.dmin is not None and out.dmax is not None:
        imp.set_display_range(out.dmin, out.dmax)
    func.update_and_draw()
    func.reset_image()


def do_wand(func) -> None:
    """`Functions.doWand()`, `Functions.java:6653-6665`."""
    from pyfiji.ij1.ij import IJ

    x = _jint(func.get_first_arg())                               # :6654
    y = _jint(func.get_next_arg())                                # :6655
    tolerance = 0.0                                               # :6656
    mode = None                                                   # :6657
    if func.interp.next_token() == ord(','):                      # :6658
        tolerance = func.get_next_arg()                           # :6659
        mode = func.get_next_string()                             # :6660
    func.interp.get_right_paren()                                 # :6662
    IJ.do_wand(x, y, tolerance, mode)                             # :6663
    func.reset_image()                                            # :6664


def set_line_width(func) -> None:
    """`Functions.setLineWidth(int)`, `Functions.java:134, :330-337`."""
    width = _jint(func.get_arg())                                 # :134
    func.globalLineWidth = width                                  # :336


def set_tool(func) -> None:
    """`Functions.setTool()`, `Functions.java:5632-5640` & `IJ.setTool`, `IJ.java:1687-1695`."""
    from pyfiji.ij1 import toolbar

    func.interp.get_left_paren()                                  # :5633
    if func.is_string_arg():                                      # :5634
        ok = toolbar.set_tool_by_name(func.get_string())          # :5635
        if not ok:                                                # :5636
            func.interp.error("Unrecognized tool name")
    else:
        toolbar.set_tool(_jint(func.interp.get_expression()))     # :5638
    func.interp.get_right_paren()                                 # :5639


def get_min_and_max(func) -> None:
    """`Functions.getMinAndMax()`, `Functions.java:3207-3218`."""
    min_var = func.get_first_variable()                           # :3208
    max_var = func.get_last_variable()                            # :3209
    imp = func.get_image()                                        # :3210
    v1, v2 = imp.display_range()                                  # :3211-3212
    cal = imp.calibration                                         # :3213
    min_var.set_value(float(cal.get_c_value(v1)))                 # :3214, :3216
    max_var.set_value(float(cal.get_c_value(v2)))                 # :3215, :3217


def get_bounds(func, int_values: bool) -> None:
    """`Functions.getBounds(boolean)`, `Functions.java:2735-2762`."""
    x_var = func.get_first_variable()                             # :2736
    y_var = func.get_next_variable()                              # :2737
    w_var = func.get_next_variable()                              # :2738
    h_var = func.get_last_variable()                              # :2739
    imp = func.get_image()                                        # :2740
    r = imp.roi                                                   # :2741
    if r is not None:                                             # :2742
        bx, by, bw, bh = (
            r.bounds_rect() if int_values else r.float_bounds()   # :2744 / :2750
        )
        x_var.set_value(float(bx))                                # :2745 / :2751
        y_var.set_value(float(by))                                # :2746 / :2752
        w_var.set_value(float(bw))                                # :2747 / :2753
        h_var.set_value(float(bh))                                # :2748 / :2754
    else:
        x_var.set_value(0.0)                                      # :2757
        y_var.set_value(0.0)                                      # :2758
        w_var.set_value(float(imp.width))                         # :2759
        h_var.set_value(float(imp.height))                        # :2760


def get_selection_coordinates(func) -> None:
    """`Functions.getCoordinates()`, `Functions.java:1466-1503`."""
    from pyfiji.ij1 import roi as roi_module

    x_var = func.get_first_array_variable()                       # :1467
    y_var = func.get_last_array_variable()                        # :1468
    imp = func.get_image()                                        # :1469
    r = imp.roi                                                   # :1470
    if r is None:                                                 # :1471
        func.interp.error("Selection required")                   # :1472
    if r.type == roi_module.LINE:                                 # :1474
        x1, y1, x2, y2 = roi_module.line_ends(r)                  # :1478-1481
        xs, ys = [float(x1), float(x2)], [float(y1), float(y2)]
    else:
        xs, ys = r.float_polygon()                                # :1483
    x_var.set_array([Variable(0, float(x), None) for x in xs])    # :1501
    y_var.set_array([Variable(0, float(y), None) for y in ys])    # :1502


def set_voxel_size(func) -> None:
    """`Functions.setVoxelSize()`, `Functions.java:3965-3977`."""
    width = func.get_first_arg()                                  # :3966
    height = func.get_next_arg()                                  # :3967
    depth = func.get_next_arg()                                   # :3968
    unit = func.get_last_string()                                 # :3969
    imp = func.get_image()                                        # :3970
    cal = imp.calibration                                         # :3971
    cal.pixel_width = width                                       # :3972
    cal.pixel_height = height                                     # :3973
    cal.pixel_depth = depth                                       # :3974
    cal.set_unit(unit)                                            # :3975
    imp.repaint_window()                                          # :3976


def _plot_descale_x(plot_obj, x: float) -> float:
    """`Plot.descaleX(int)`, `Plot.java:1796-1801`."""
    if plot_obj.x_min == plot_obj.x_max:                          # :1797
        return float(plot_obj.x_min)
    xv = (x - plot_obj.x_base_pxl) / plot_obj.x_scale + plot_obj.x_min  # :1798
    if plot_obj.log_x_axis:                                       # :1799
        xv = 10.0 ** xv
    return float(xv)                                              # :1800


def _plot_descale_y(plot_obj, y: float) -> float:
    """`Plot.descaleY(int)`, `Plot.java:1805-1810`."""
    if plot_obj.y_min == plot_obj.y_max:                          # :1806
        return float(plot_obj.y_min)
    yv = (plot_obj.y_base_pxl - y) / plot_obj.y_scale + plot_obj.y_min  # :1807
    if plot_obj.log_y_axis:                                       # :1808
        yv = 10.0 ** yv
    return float(yv)                                              # :1809


def _cal_raw_y_with_height(cal, y: float, image_height: int) -> float:
    """`Calibration.getRawY(double, int)`, `Calibration.java:249-257`."""
    from pyfiji.ij1 import analyzer, measurements

    if cal.invert_y or (analyzer.get_measurements() & measurements.INVERT_Y) != 0:  # :250
        if cal.y_origin != 0.0:                                   # :251
            return cal.y_origin - y / cal.pixel_height            # :252
        return image_height - y / cal.pixel_height - 1.0          # :254
    return y / cal.pixel_height + cal.y_origin                    # :256


def _cal_raw_z(cal, z: float) -> float:
    """`Calibration.getRawZ(double)`, `Calibration.java:243-245`."""
    return z / cal.pixel_depth + cal.z_origin                     # :244


def to_scaled(func) -> None:
    """`Functions.toScaled()`, `Functions.java:7715-7755`."""
    from pyfiji.ij1 import plot as plot_module

    imp = func.get_image()                                        # :7716
    plot_obj = imp.get_property(plot_module.PROPERTY_KEY)         # :7717
    height = imp.height                                           # :7718
    cal = imp.calibration                                         # :7719
    func.interp.get_left_paren()                                  # :7720
    if func.is_array_arg():                                       # :7721
        xs = func.get_array()                                     # :7722
        func.interp.get_comma()                                   # :7723
        ys = func.get_array()                                     # :7724
        func.interp.get_right_paren()                             # :7725
        for v in xs:                                              # :7726
            val = v.get_value()
            v.set_value(
                cal.get_x(val) if plot_obj is None
                else _plot_descale_x(plot_obj, _jint(val + 0.5))  # :7727
            )
        for v in ys:                                              # :7728
            val = v.get_value()
            v.set_value(
                cal.get_y_with_height(val, height) if plot_obj is None
                else _plot_descale_y(plot_obj, _jint(val + 0.5))  # :7729
            )
        return
    xv = func.get_variable()                                      # :7731
    yv = None                                                     # :7732
    zv = None                                                     # :7733
    two_args = func.interp.next_token() == ord(',')               # :7734
    if two_args:                                                  # :7735
        func.interp.get_comma()                                   # :7736
        yv = func.get_variable()                                  # :7737
    three_args = func.interp.next_token() == ord(',')             # :7739
    if three_args:                                                # :7740
        func.interp.get_comma()                                   # :7741
        zv = func.get_variable()                                  # :7742
    func.interp.get_right_paren()                                 # :7744
    x = xv.get_value()                                            # :7745
    if two_args:                                                  # :7746
        y = yv.get_value()                                        # :7747
        xv.set_value(
            cal.get_x(x) if plot_obj is None
            else _plot_descale_x(plot_obj, _jint(x + 0.5))        # :7748
        )
        yv.set_value(
            cal.get_y_with_height(y, height) if plot_obj is None
            else _plot_descale_y(plot_obj, _jint(y + 0.5))        # :7749
        )
        if three_args:                                            # :7750
            zv.set_value(cal.get_z(zv.get_value()))               # :7751
    else:
        xv.set_value(x * cal.pixel_width)                         # :7753


def to_unscaled(func) -> None:
    """`Functions.toUnscaled()`, `Functions.java:7757-7797`."""
    from pyfiji.ij1 import plot as plot_module

    imp = func.get_image()                                        # :7758
    plot_obj = imp.get_property(plot_module.PROPERTY_KEY)         # :7759
    height = imp.height                                           # :7760
    cal = imp.calibration                                         # :7761
    func.interp.get_left_paren()                                  # :7762
    if func.is_array_arg():                                       # :7763
        xs = func.get_array()                                     # :7764
        func.interp.get_comma()                                   # :7765
        ys = func.get_array()                                     # :7766
        func.interp.get_right_paren()                             # :7767
        for v in xs:                                              # :7768
            val = v.get_value()
            v.set_value(
                cal.get_raw_x(val) if plot_obj is None
                else plot_obj.scale_x_to_pxl(val)                 # :7769
            )
        for v in ys:                                              # :7770
            val = v.get_value()
            v.set_value(
                _cal_raw_y_with_height(cal, val, height) if plot_obj is None
                else plot_obj.scale_y_to_pxl(val)                 # :7771
            )
        return
    xv = func.get_variable()                                      # :7773
    yv = None                                                     # :7774
    zv = None                                                     # :7775
    two_args = func.interp.next_token() == ord(',')               # :7776
    if two_args:                                                  # :7777
        func.interp.get_comma()                                   # :7778
        yv = func.get_variable()                                  # :7779
    three_args = func.interp.next_token() == ord(',')             # :7781
    if three_args:                                                # :7782
        func.interp.get_comma()                                   # :7783
        zv = func.get_variable()                                  # :7784
    func.interp.get_right_paren()                                 # :7786
    x = xv.get_value()                                            # :7787
    if two_args:                                                  # :7788
        y = yv.get_value()                                        # :7789
        xv.set_value(
            cal.get_raw_x(x) if plot_obj is None
            else plot_obj.scale_x_to_pxl(x)                       # :7790
        )
        yv.set_value(
            _cal_raw_y_with_height(cal, y, height) if plot_obj is None
            else plot_obj.scale_y_to_pxl(y)                       # :7791
        )
        if three_args:                                            # :7792
            zv.set_value(_cal_raw_z(cal, zv.get_value()))         # :7793
    else:
        xv.set_value(x / cal.pixel_width)                         # :7795


def _get_image_arg(func):
    """`Functions.getImageArg()`, `Functions.java:4276-4287`."""
    from pyfiji.ij1.window_manager import WindowManager

    if func.is_string_arg():                                      # :4278
        img = WindowManager.get_image_by_title(func.get_string())  # :4279-4280
    else:
        img = WindowManager.get_image(_jint(func.interp.get_expression()))  # :4282-4283
    if img is None:                                               # :4285
        func.interp.error("Image not found")
    return img


def image_calculator(func) -> None:
    """`Functions.imageCalculator()`, `Functions.java:4289-4299` & `ImageCalculator.java:115-126`."""
    from pyfiji.ij1 import image_calculator as ic_module
    from pyfiji.ij1.ij import IJ

    operator = func.get_first_string()                            # :4290
    func.interp.get_comma()                                       # :4291
    img1 = _get_image_arg(func)                                   # :4292
    func.interp.get_comma()                                       # :4293
    img2 = _get_image_arg(func)                                   # :4294
    func.interp.get_right_paren()                                 # :4295
    ic = ic_module.ImageCalculator()                              # :4296
    ic.macro_call = True                                          # ImageCalculator.java:123
    ic_module.operator = ic_module.get_operator(operator)         # ImageCalculator.java:117
    if ic_module.operator == -1:                                  # ImageCalculator.java:118-119
        IJ.error("Image Calculator", "No valid operator")
    else:
        ic_module.create_window = "create" in operator            # ImageCalculator.java:120
        ic_module.float_result = "32" in operator or "float" in operator  # ImageCalculator.java:121
        ic.process_stack = "stack" in operator                    # ImageCalculator.java:122
        img3 = ic.calculate(img1, img2, True)                     # ImageCalculator.java:124
        if img3 is not None:                                      # ImageCalculator.java:125
            img3.show()
    func.reset_image()                                            # :4298


def get_histogram(func) -> None:
    """`Functions.getHistogram()`, `Functions.java:1920-1987`."""
    from pyfiji.ij1 import (
        image_processor,
        image_statistics,
        measurements as meas,
        plugin_filter_runner,
    )
    from pyfiji.ij1.image_plus import GRAY16
    from pyfiji.ij1.macro_constants import NUMBER

    func.interp.get_left_paren()                                  # :1921
    values = None                                                 # :1922
    if func.interp.next_token() == NUMBER:                        # :1923
        func.interp.get_expression()                              # :1924
    else:
        values = func.get_array_variable()                        # :1926
    counts = func.get_next_array_variable()                       # :1927
    func.interp.get_comma()                                       # :1928
    n_bins = _jint(func.interp.get_expression())                  # :1929
    imp = func.get_image()                                        # :1930
    hist_min = 0.0                                                # :1931
    hist_max = 0.0                                                # :1931
    set_min_max = False                                           # :1932
    bit_depth = imp.bit_depth()                                   # :1933
    if func.interp.next_token() == ord(','):                      # :1934
        hist_min = func.get_next_arg()                            # :1935
        hist_max = func.get_last_arg()                            # :1936
        if bit_depth in (8, 24):                                  # :1937
            func.interp.error(
                "16 or 32-bit image required to set histMin and histMax")  # :1938
        set_min_max = True                                        # :1939
    else:
        func.interp.get_right_paren()                             # :1941
    if n_bins == 65536 and bit_depth == 16:                       # :1942
        rect = imp.roi.bounds_rect() if imp.roi is not None else None
        mask = plugin_filter_runner.mask_of(imp)
        hist = image_statistics.get_histogram(imp.processor(), rect, mask)  # :1948
        array = counts.get_array()                                # :1943
        if array is not None and len(array) == n_bins:            # :1949
            for i in range(n_bins):                               # :1950-1951
                array[i].set_value(float(hist[i]))
        else:
            counts.set_array([Variable(0, float(hist[i]), None) for i in range(n_bins)])  # :1953
        return                                                    # :1954
    custom_8bit = False                                           # :1957
    m_flags = meas.AREA + meas.MEAN + meas.MODE + meas.MIN_MAX
    if bit_depth in (8, 24) and n_bins != 256:                    # :1958
        short_plane = image_processor.convert_to_short(imp.processor(), False)  # :1959
        imp2 = imp.create_image_plus()                            # :1960
        imp2.set_processor(None, short_plane.pixels, GRAY16)      # :1961
        stats = imp2.get_statistics(m_flags, n_bins, 0.0, 256.0)  # :1962
        custom_8bit = True                                        # :1963
    elif set_min_max:                                             # :1964
        stats = imp.get_statistics(m_flags, n_bins, hist_min, hist_max)  # :1965
    else:
        stats = imp.get_statistics(m_flags, n_bins)               # :1967
    if values is not None:                                        # :1968
        cal = imp.calibration                                     # :1969
        value = float(cal.get_c_value(stats.hist_min))            # :1971
        inc = 1.0                                                 # :1972
        if bit_depth in (16, 32) or cal.calibrated() or custom_8bit:  # :1973
            inc = (float(cal.get_c_value(stats.hist_max))
                   - float(cal.get_c_value(stats.hist_min))) / stats.n_bins  # :1974
        val_vars = []                                             # :1975-1979
        for _ in range(n_bins):
            val_vars.append(Variable(0, value, None))
            value += inc
        values.set_array(val_vars)
    array = counts.get_array()                                    # :1981
    if array is not None and len(array) == n_bins:                # :1982
        for i in range(n_bins):                                   # :1983-1984
            array[i].set_value(float(stats.histogram[i]))
    else:
        counts.set_array(
            [Variable(0, float(stats.histogram[i]), None) for i in range(n_bins)]
        )                                                         # :1986


def set_rgb_weights(func) -> None:
    """`Functions.setRGBWeights()`, `Functions.java:4301-4308`."""
    from pyfiji.ij1 import color_processor

    r = func.get_first_arg()                                      # :4302
    g = func.get_next_arg()                                       # :4303
    b = func.get_last_arg()                                       # :4304
    if getattr(func.interp, "rgbWeights", None) is None:          # :4305
        func.interp.rgbWeights = color_processor.weighting_factors()  # :4306
    color_processor.set_weighting_factors(r, g, b)                # :4307


def setup_undo(func) -> None:
    """`Functions.doFunction` `SETUP_UNDO` arm (`Functions.java:155`)."""
    from pyfiji.ij1 import undo

    func.interp.get_parens()                                      # :155
    undo.Undo.setup(undo.MACRO, func.get_image())                 # :155


def _resolve_drawing_value(func, plane):
    """`Functions.getProcessor:929-934`'s three-way chain as a `fill_value` argument."""
    from pyfiji.ij1 import image_processor, toolbar

    if func.globalColor is not None:                              # :929-930
        return image_processor.color_value(plane, func.globalColor)
    if not math.isnan(func.globalValue):                          # :931-932
        return float(func.globalValue)
    return image_processor.color_value(plane, toolbar.get_foreground_color())  # :934


def do_ip_method(func, identifier: int) -> None:
    """`Functions.doIPMethod(int)`, `Functions.java:1052-1074` (`snapshot`, `reset`, `fill`)."""
    from pyfiji.ij1 import image_processor, plugin_filter_runner
    from pyfiji.ij1.image_plus import GRAY16, GRAY32

    func.interp.get_parens()                                      # :1053
    imp = func.get_image()                                        # :1054
    plane = imp.processor()
    key = (imp.id, imp.current_slice)
    if identifier == 333:  # SNAPSHOT                             # :1056
        plane, snap_pixels = image_processor.snapshot(plane)
        if plane.image_type in (GRAY16, GRAY32) and plane.dmin is not None and plane.dmax is not None:
            imp.set_display_range(plane.dmin, plane.dmax)
        func._snapshots[key] = snap_pixels
    elif identifier == 334:  # RESET                              # :1057
        snap_pixels = func._snapshots.get(key)
        if snap_pixels is not None:
            out = image_processor.reset(plane, snap_pixels)       # :1058
            if plane.image_type == GRAY16 and out.dmin is not None and out.dmax is not None:
                imp.set_display_range(out.dmin, out.dmax)
        func.updateNeeded = True                                  # :1059
    elif identifier == 335:  # FILL                               # :1061
        r = imp.roi                                               # :1063
        value = _resolve_drawing_value(func, plane)
        if r is None:                                             # :1064
            out = image_processor.fill(plane, None, value)        # :1065-1066
        else:
            rect = r.bounds_rect()                                # :1068
            mask = plugin_filter_runner.mask_of(imp)              # :1069
            if mask is not None:
                mask = image_processor.set_roi_mask(plane, rect, mask)
            out = image_processor.fill(plane, rect, value, mask)  # :1069
        imp.plane()[...] = out.pixels
        imp.update_and_draw()                                     # :1071


def change_values(func) -> None:
    """`Functions.changeValues()`, `Functions.java:1135-1179`."""
    from pyfiji.ij1 import image_processor, plugin_filter_runner
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32

    darg1 = func.get_first_arg()                                  # :1136
    darg2 = func.get_next_arg()                                   # :1137
    darg3 = func.get_last_arg()                                   # :1138
    imp = func.get_image()                                        # :1139
    plane = imp.processor()                                       # :1140
    r = imp.roi                                                   # :1141
    rect = None
    mask = None
    if r is not None and r.is_area():                             # :1143-1148
        rect = r.bounds_rect()
        raw_mask = plugin_filter_runner.mask_of(imp)
        if raw_mask is not None:
            mask = image_processor.set_roi_mask(plane, rect, raw_mask)
    x0, y0, rw, rh = image_processor.set_roi(plane, rect)         # :1151-1155
    if rw > 0 and rh > 0:
        pixels = imp.plane()
        region = pixels[y0:y0 + rh, x0:x0 + rw]
        img_type = plane.image_type
        if img_type == GRAY32:                                    # :1156
            vals = region.astype(np.float64)
            if math.isnan(darg1) and math.isnan(darg2):           # :1166
                hit = np.isnan(vals)
            else:
                hit = (vals >= darg1) & (vals <= darg2)           # :1165
            if mask is not None and mask.shape == region.shape:   # :1176
                hit = hit & (mask != 0)
            region[hit] = np.float32(darg3)                       # :1170
        elif imp.bit_depth() == 24 or img_type == COLOR_RGB:      # :1157
            lo = _jint(darg1) & 0xFFFFFF                          # :1158
            hi = _jint(darg2) & 0xFFFFFF                          # :1159
            vals = region.astype(np.int64) & 0xFFFFFF             # :1164
            hit = (vals >= lo) & (vals <= hi)                     # :1165
            if mask is not None and mask.shape == region.shape:   # :1176
                hit = hit & (mask != 0)
            region[hit] = np.uint32(_jint(darg3) & 0xFFFFFFFF)    # :1172
        else:
            vals = region.astype(np.int64)                        # :1164
            hit = (vals >= darg1) & (vals <= darg2)               # :1165
            if mask is not None and mask.shape == region.shape:   # :1176
                hit = hit & (mask != 0)
            rep = _jint(darg3)                                    # :1172
            if img_type == GRAY16:
                rep = 65535 if rep > 65535 else (0 if rep < 0 else rep)
                region[hit] = np.uint16(rep)
            else:
                rep = 255 if rep > 255 else (0 if rep < 0 else rep)
                region[hit] = np.uint8(rep)
    imp.update_and_draw()                                         # :1177
    func.updateNeeded = False                                     # :1178


def move_to(func) -> None:
    """`Functions.moveTo()`, `Functions.java:1017-1024`."""
    func.interp.get_left_paren()                                  # :1018
    x = _jround(func.interp.get_expression())                     # :1019
    func.interp.get_comma()                                       # :1020
    y = _jround(func.interp.get_expression())                     # :1021
    func.interp.get_right_paren()                                 # :1022
    imp = func.get_image()                                        # :1023
    func._pen_pos[imp.id] = (x, y)                                # :1023


def line_to(func) -> None:
    """`Functions.lineTo()`, `Functions.java:1026-1035`."""
    from pyfiji.ij1 import image_processor

    func.interp.get_left_paren()                                  # :1027
    x = _jround(func.interp.get_expression())                     # :1028
    func.interp.get_comma()                                       # :1029
    y = _jround(func.interp.get_expression())                     # :1030
    func.interp.get_right_paren()                                 # :1031
    imp = func.get_image()                                        # :1032
    plane = imp.processor()
    cx, cy = func._pen_pos.get(imp.id, (0, 0))
    value = _resolve_drawing_value(func, plane)
    line_width = max(func.globalLineWidth, 1)
    out = image_processor.draw_line(plane, cx, cy, x, y, value, line_width=line_width)  # :1033
    imp.plane()[...] = out.pixels
    func._pen_pos[imp.id] = (x, y)
    func.update_and_draw()                                        # :1034


def draw_line(func) -> None:
    """`Functions.drawLine()`, `Functions.java:1037-1050`."""
    from pyfiji.ij1 import image_processor

    func.interp.get_left_paren()                                  # :1038
    x1 = _jround(func.interp.get_expression())                    # :1039
    func.interp.get_comma()                                       # :1040
    y1 = _jround(func.interp.get_expression())                    # :1041
    func.interp.get_comma()                                       # :1042
    x2 = _jround(func.interp.get_expression())                    # :1043
    func.interp.get_comma()                                       # :1044
    y2 = _jround(func.interp.get_expression())                    # :1045
    func.interp.get_right_paren()                                 # :1046
    imp = func.get_image()                                        # :1047
    plane = imp.processor()
    value = _resolve_drawing_value(func, plane)
    line_width = max(func.globalLineWidth, 1)
    out = image_processor.draw_line(plane, x1, y1, x2, y2, value, line_width=line_width)  # :1048
    imp.plane()[...] = out.pixels
    func._pen_pos[imp.id] = (x2, y2)
    func.update_and_draw()                                        # :1049


def draw_or_fill(func, identifier: int) -> None:
    """`Functions.drawOrFill(int)`, `Functions.java:3813-3826` (`drawRect`, `fillRect`, `drawOval`, `fillOval`)."""
    from pyfiji.ij1 import image_processor, roi as roi_module

    x = _jint(func.get_first_arg())                               # :3814
    y = _jint(func.get_next_arg())                                # :3815
    width = _jint(func.get_next_arg())                            # :3816
    height = _jint(func.get_last_arg())                           # :3817
    imp = func.get_image()                                        # :3818
    plane = imp.processor()
    value = _resolve_drawing_value(func, plane)
    line_width = max(func.globalLineWidth, 1)
    if identifier == 388:  # DRAW_RECT                            # :3820
        out = image_processor.draw_rect(
            plane, x, y, width, height, value, line_width=line_width)
    elif identifier == 376:  # FILL_RECT                          # :3821
        out = image_processor.fill_rect(plane, x, y, width, height, value)
    elif identifier == 389:  # DRAW_OVAL                          # :3822
        if width * height > 4 * plane.width * plane.height:       # ImageProcessor.java:1331
            out = plane
        else:
            xs, ys = roi_module.oval_polygon(x, y, max(width, 1), max(height, 1))
            out = image_processor.draw_polygon(
                plane, xs, ys, value, line_width=line_width)
    else:  # FILL_OVAL (390)                                      # :3823
        out = image_processor.fill_oval(plane, x, y, width, height, value)
    if out is not plane:
        imp.plane()[...] = out.pixels
    func.update_and_draw()                                        # :3825


# ---------------------------------------------------------------------------
# Batch 27 (`B27-3`): Remaining core built-ins
# ---------------------------------------------------------------------------

def run_macro(func) -> str:
    """`Functions.runMacro(boolean)` (`eval=false`), `Functions.java:3778-3798`."""
    from pyfiji.ij1.ij import IJ

    func.interp.get_left_paren()                                  # :3779
    name = func.get_string()                                      # :3780
    arg = None                                                    # :3781
    if func.interp.next_token() == ord(','):                      # :3782
        func.interp.get_comma()                                   # :3783
        arg = func.get_string()                                   # :3784
    func.interp.get_right_paren()                                 # :3786
    out = IJ.run_macro_file(name, arg)                            # :3797
    return out if out is not None else ""


def _get_window_title() -> str:
    """`Functions.getWindowTitle()`, `Functions.java:1736-1747`."""
    from pyfiji.ij1.window_manager import WindowManager

    win = WindowManager.get_active_window()                       # :1737
    if win is None:                                               # :1739
        return ""                                                 # :1740
    get_title_fn = getattr(win, "get_title", None)
    if callable(get_title_fn):
        title = get_title_fn()
        return title if title is not None else ""
    title = getattr(win, "title", None)
    return title if isinstance(title, str) else ""                # :1746


def _get_window_type() -> str:
    """`Functions.getWindowType()`, `Functions.java:1749-1775`."""
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.window_manager import WindowManager

    win = WindowManager.get_active_window()                       # :1750
    if win is None:                                               # :1751
        return ""                                                 # :1752
    if text_window.is_text_window(win):                           # :1754
        tp = win.get_text_panel()                                 # :1755
        if not tp.column_headings and tp.results_table is None:   # :1756
            return "Text"                                         # :1757
        if tp.results_table is not None:                          # :1759
            return "ResultsTable"                                 # :1760
        return "Table"                                            # :1762
    cls_name = type(win).__name__
    if cls_name == "PlotWindow":                                  # :1764
        return "Plot"                                             # :1765
    if cls_name == "HistogramWindow":                             # :1766
        return "Histogram"                                        # :1767
    if hasattr(win, "imp") or cls_name in ("ImageWindow", "StackWindow"):  # :1768
        return "Image"                                            # :1769
    return cls_name                                               # :1772


def _get_window_contents(func) -> str:
    """`Functions.getWindowContents()`, `Functions.java:1777-1788`."""
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.window_manager import WindowManager

    frame = WindowManager.front_window                            # :1778
    if frame is not None and text_window.is_text_window(frame):   # :1779
        return frame.get_text_panel().get_text()                  # :1780-1781
    return get_image_info_str(func)                               # :1787


def _get_info_key(func, key: str) -> str:
    """`Functions.getInfo(String)`, `Functions.java:1643-1734`."""
    from pyfiji.ij1 import (
        colors,
        image_window,
        system_properties,
        threshold_adjuster,
    )
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import _to_lower_us
    from pyfiji.ij1.macro_runner import Macro_Runner

    lowercase_key = _to_lower_us(key)                             # :1644
    if lowercase_key == "command.name":                           # :1646
        return "null"                                             # :1647
    if lowercase_key == "overlay":                                # :1648
        ov = func.get_image().overlay                             # :1649
        return "" if ov is None else ov.to_string()               # :1650-1653
    if lowercase_key == "log":                                    # :1654
        return "\n".join(IJ.logs) + "\n" if IJ.logs else ""       # :1655-1656
    if "." not in key:                                            # :1657
        val = func.get_image().get_string_property(key)           # :1658-1659
        if val is not None:                                       # :1660
            return val
        return ""                                                 # :1733
    if lowercase_key == "micrometer.abbreviation":                # :1661
        return "\u00b5m"                                          # :1662
    if lowercase_key == "image.title":                            # :1663
        return func.get_image().title                             # :1664
    if lowercase_key == "image.subtitle":                         # :1665
        imp = func.get_image()                                    # :1666
        win = imp.get_window()                                    # :1667
        if win is None:                                           # :1668
            return ""
        if hasattr(win, "create_subtitle"):
            return win.create_subtitle()
        return image_window.subtitle(
            imp.width, imp.height, imp.bit_depth(),
            imp.stack_size(), imp.current_slice,
            imp.short_slice_label(imp.current_slice),
        )
    if lowercase_key == "slice.label":                            # :1669
        imp = func.get_image()                                    # :1670
        if imp.stack_size() == 1:                                 # :1672
            label = imp.get_prop("Slice_Label")                   # :1673
        else:                                                     # :1674
            label = imp.short_slice_label(imp.current_slice)      # :1675
        return label if label is not None else ""                 # :1676
    if lowercase_key == "window.contents":                        # :1677
        return _get_window_contents(func)                         # :1678
    if lowercase_key == "image.description":                      # :1679
        fi = func.get_image().original_file_info()                # :1681
        desc = fi.description if fi is not None else ""           # :1682
        return desc if desc is not None else ""                   # :1683-1684
    if lowercase_key == "image.filename":                         # :1685
        fi = func.get_image().original_file_info()                # :1687
        return fi.file_name if (fi is not None and fi.file_name is not None) else ""  # :1688-1689
    if lowercase_key == "image.directory":                        # :1690
        fi = func.get_image().original_file_info()                # :1692
        return fi.directory if (fi is not None and fi.directory is not None) else ""  # :1693-1694
    if lowercase_key in ("selection.name", "roi.name"):           # :1695
        r = func.get_image().roi                                  # :1696-1697
        name = r.name if r is not None else None                  # :1698
        return name if name is not None else ""                   # :1699
    if lowercase_key in ("selection.color", "roi.color"):         # :1700
        r = func.get_image().roi                                  # :1701-1702
        if r is None:                                             # :1703
            func.interp.error("No selection")                     # :1704
        return colors.color_to_string(r.stroke_color)             # :1705-1706
    if lowercase_key == "font.name":                              # :1707
        func.reset_image()                                        # :1708
        return func.font[0] if func.font is not None else "SansSerif"  # :1711
    if lowercase_key == "threshold.method":                       # :1712
        return threshold_adjuster.get_method()                    # :1713
    if lowercase_key == "threshold.mode":                         # :1714
        return threshold_adjuster.get_mode()                      # :1715
    if lowercase_key == "window.type":                            # :1716
        return _get_window_type()                                 # :1717
    if lowercase_key in ("window.title", "window.name"):          # :1718
        return _get_window_title()                                # :1719
    if lowercase_key == "macro.filepath":                         # :1720
        path = Macro_Runner.file_path                             # :1721
        return path if path is not None else "null"               # :1722
    val = system_properties.get_property(key)                     # :1726
    return "Invalid key" if val is None else val                  # :1728-1731


def get_info(func) -> str:
    """`Functions.getInfo()`, `Functions.java:1633-1641`."""
    from pyfiji.ij1.macro_constants import STRING_CONSTANT

    if (func.interp.next_next_token() == STRING_CONSTANT
            or (func.interp.next_token() == ord('(')
                and func.interp.next_next_token() != ord(')'))):  # :1634-1635
        return _get_info_key(func, func.get_string_arg())         # :1636
    func.interp.get_parens()                                      # :1638
    return _get_window_contents(func)                             # :1639


def get_image_info_str(func) -> str:
    """`Functions.getImageInfo()`, `Functions.java:1790-1794`."""
    from pyfiji.ij1.image_info import ImageInfo

    imp = func.get_image()                                        # :1791
    return ImageInfo().get_image_info(imp)                        # :1792-1793


def get_image_info(func) -> str:
    """`Functions.getStringFunction` `GET_IMAGE_INFO` arm (`Functions.java:262`)."""
    func.interp.get_parens()                                      # :262
    return get_image_info_str(func)                               # :262


def make_selection(func) -> None:
    """`Functions.makeSelection()`, `Functions.java:2078-2185`."""
    from pyfiji.ij1 import colors, roi as roi_module
    from pyfiji.ij1.interpreter import _to_lower_us

    type_str = None                                               # :2079
    roi_type = -1                                                 # :2080
    func.interp.get_left_paren()                                  # :2081
    if func.is_string_arg():                                      # :2082
        type_str = _to_lower_us(func.get_string())                # :2083
        roi_type = roi_module.POLYGON                             # :2084
        if "free" in type_str:                                    # :2085
            roi_type = roi_module.FREEROI                         # :2086
        if "traced" in type_str:                                  # :2087
            roi_type = roi_module.TRACED_ROI                      # :2088
        if "line" in type_str:                                    # :2089
            if "free" in type_str:                                # :2090
                roi_type = roi_module.FREELINE                    # :2091
            else:
                roi_type = roi_module.POLYLINE                    # :2093
        if "angle" in type_str:                                   # :2095
            roi_type = roi_module.ANGLE                           # :2096
        if any(tok in type_str for tok in ("point", "cross", "circle", "dot")):  # :2097
            roi_type = roi_module.POINT                           # :2098
    else:
        roi_type = _jint(func.interp.get_expression())            # :2100
        if roi_type < 0 or roi_type == roi_module.COMPOSITE:      # :2101
            func.interp.error(f"Invalid selection type ({roi_type})")  # :2102
        if roi_type == roi_module.RECTANGLE:                      # :2103
            roi_type = roi_module.POLYGON
        if roi_type == roi_module.OVAL:                           # :2104
            roi_type = roi_module.FREEROI

    x = func.get_next_array()                                     # :2106
    n = len(x)                                                    # :2107
    func.interp.get_comma()                                       # :2108
    y = func.get_numeric_array()                                  # :2109
    if func.interp.next_token() == ord(','):                      # :2110
        n = _jint(func.get_last_arg())                            # :2111
        if n > len(x) or n > len(y):                              # :2112
            func.interp.error("Array too short")                  # :2113
    else:
        func.interp.get_right_paren()                             # :2115
        if len(y) != n:                                           # :2116
            func.interp.error("Arrays are not the same length")   # :2117

    imp = func.get_image()                                        # :2119
    float_coords = False                                          # :2120
    for i in range(n):                                            # :2121
        if _jint(x[i]) != x[i] or _jint(y[i]) != y[i]:            # :2122
            float_coords = True                                   # :2123
            break                                                 # :2124
    if float_coords:                                              # :2131
        coords_x = [float(x[i]) for i in range(n)]
        coords_y = [float(y[i]) for i in range(n)]
    else:                                                         # :2138
        coords_x = [_jround(x[i]) for i in range(n)]              # :2142
        coords_y = [_jround(y[i]) for i in range(n)]              # :2143

    if roi_type == roi_module.LINE:                               # :2147
        if n != 2:                                                # :2148
            func.interp.error("2 element arrays expected")        # :2149
        r = _new_line_roi(float(coords_x[0]), float(coords_y[0]),
                          float(coords_x[1]), float(coords_y[1]))  # :2151 / :2153
    elif roi_type == roi_module.POINT:                            # :2154
        r = roi_module.polygon_roi_from_points(
            coords_x, coords_y, roi_module.POINT, sub_pixel=float_coords
        )                                                         # :2164 / :2166 / :2168
        if type_str is not None and type_str != "point":          # :2155
            r.stroke_color = colors.get_color(type_str, roi_module.get_color())  # PointRoi.java:170
    else:                                                         # :2169
        r = roi_module.polygon_roi_from_points(
            coords_x, coords_y, roi_type, sub_pixel=float_coords
        )                                                         # :2171 / :2173

    previous_roi = imp.roi                                        # :2175
    if func.shiftKeyDown or func.altKeyDown:                      # :2176
        imp.save_roi()
    imp.set_roi(r)                                                # :2177
    if roi_type in (roi_module.POLYGON, roi_module.FREEROI):      # :2178
        r = imp.roi                                               # :2179
        if previous_roi is not None and r is not None:            # :2180-2181
            roi_module.set_previous_roi(previous_roi)
            r.update(func.shiftKeyDown, func.altKeyDown, imp=imp)
    func.updateNeeded = False                                     # :2183
    func.shiftKeyDown = func.altKeyDown = False                   # :2184


def make_ellipse(func) -> None:
    """`Functions.makeEllipse()`, `Functions.java:5882-5898` & `EllipseRoi.java:18-81`."""
    from pyfiji.ij1 import roi as roi_module

    imp = func.get_image()                                        # :5883
    previous_roi = imp.roi                                        # :5884
    if func.shiftKeyDown or func.altKeyDown:                      # :5885
        imp.save_roi()                                            # :5886
    x1 = func.get_first_arg()                                     # :5887
    y1 = func.get_next_arg()                                      # :5888
    x2 = func.get_next_arg()                                      # :5889
    y2 = func.get_next_arg()                                      # :5890
    aspect_ratio = func.get_last_arg()                            # :5891
    if aspect_ratio < 0.0:                                        # EllipseRoi.java:20
        aspect_ratio = 0.0
    if aspect_ratio > 1.0:                                        # EllipseRoi.java:21
        aspect_ratio = 1.0
    center_x = (x1 + x2) / 2.0                                    # EllipseRoi.java:56
    center_y = (y1 + y2) / 2.0                                    # EllipseRoi.java:57
    dx = x2 - x1                                                  # EllipseRoi.java:58
    dy = y2 - y1                                                  # EllipseRoi.java:59
    major = math.sqrt(dx * dx + dy * dy)                          # EllipseRoi.java:60
    minor = major * aspect_ratio                                  # EllipseRoi.java:61
    alpha = math.atan2(dy, dx) * 180.0 / math.pi                  # EllipseRoi.java:62-63
    vertices = 72                                                 # EllipseRoi.java:12
    xpf: list[float] = []
    ypf: list[float] = []
    for i in range(vertices):                                     # EllipseRoi.java:65
        beta1 = (i * 360.0 / vertices) / 180.0 * math.pi          # EllipseRoi.java:66-67
        ddx = math.cos(beta1) * major / 2.0                       # EllipseRoi.java:68
        ddy = math.sin(beta1) * minor / 2.0                       # EllipseRoi.java:69
        beta2 = math.atan2(ddy, ddx)                              # EllipseRoi.java:70
        rad = math.sqrt(ddx * ddx + ddy * ddy)                    # EllipseRoi.java:71
        beta3 = beta2 + alpha / 180.0 * math.pi                   # EllipseRoi.java:72
        xpf.append(float(np.float32(center_x + math.cos(beta3) * rad)))  # EllipseRoi.java:73-75
        ypf.append(float(np.float32(center_y + math.sin(beta3) * rad)))  # EllipseRoi.java:74-76
    r = roi_module.polygon_roi_from_points(
        xpf, ypf, roi_module.FREEROI, sub_pixel=True
    )                                                             # :5892, EllipseRoi.java:19
    imp.set_roi(r)                                                # :5893
    if previous_roi is not None and r is not None:                # :5894-5895
        roi_module.set_previous_roi(previous_roi)
        r.update(func.shiftKeyDown, func.altKeyDown, imp=imp)
    func.reset_image()                                            # :5896
    func.shiftKeyDown = func.altKeyDown = False                   # :5897


def make_point(func) -> None:
    """`Functions.makePoint()`, `Functions.java:5849-5865`."""
    from pyfiji.ij1 import colors, roi as roi_module

    x = func.get_first_arg()                                      # :5850
    y = func.get_next_arg()                                       # :5851
    options = None                                                # :5852
    if func.interp.next_token() == ord(','):                      # :5853
        options = func.get_next_string()                          # :5854
    func.interp.get_right_paren()                                 # :5855
    imp = func.get_image()
    is_int = (_jint(x) == x and _jint(y) == y)                    # :5857
    if is_int:
        r = roi_module.polygon_roi_from_points(
            [_jint(x)], [_jint(y)], roi_module.POINT, sub_pixel=False
        )
    else:
        r = roi_module.polygon_roi_from_points(
            [float(x)], [float(y)], roi_module.POINT, sub_pixel=True
        )
    if options is not None:                                       # :5861
        r.stroke_color = colors.get_color(options, roi_module.get_color())  # PointRoi.java:170
    imp.set_roi(r)                                                # :5858/:5860/:5862
    func.reset_image()                                            # :5863
    func.shiftKeyDown = func.altKeyDown = False                   # :5864


def flood_fill(func) -> None:
    """`Functions.floodFill()`, `Functions.java:3938-3957`."""
    from pyfiji.ij1.flood_filler import FloodFiller
    from pyfiji.ij1.image_plus import GRAY32

    x = _jint(func.get_first_arg())                               # :3939
    y = _jint(func.get_next_arg())                                # :3940
    four_connected = True                                         # :3941
    if func.interp.next_token() == ord(','):                      # :3942
        s = func.get_last_string()                                # :3943
        if "8" in s:                                              # :3944
            four_connected = False                                # :3945
    else:
        func.interp.get_right_paren()                             # :3947
    imp = func.get_image()
    plane = imp.processor()                                       # :3948
    raw_val = _resolve_drawing_value(func, plane)
    fill_val = float(raw_val) if plane.image_type == GRAY32 else int(raw_val)
    ff = FloodFiller(imp.plane())                                 # :3949
    if four_connected:                                            # :3950
        ff.fill(x, y, fill_val)                                   # :3951
    else:
        ff.fill8(x, y, fill_val)                                  # :3953
    func.update_and_draw()                                        # :3954


def string_to_paste_mode(mode: str | None) -> int:
    """`IJ.stringToPasteMode(String)`, `IJ.java:1770-1802`."""
    from pyfiji.ij1 import blitter
    from pyfiji.ij1.interpreter import _to_lower_us

    if mode is None:                                              # IJ.java:1771
        return blitter.COPY                                       # IJ.java:1772
    m_str = _to_lower_us(mode)                                    # IJ.java:1773
    m = blitter.COPY                                              # IJ.java:1774
    if m_str.startswith("ble") or m_str.startswith("ave"):        # IJ.java:1775
        m = blitter.AVERAGE                                       # IJ.java:1776
    elif m_str.startswith("diff"):                                # IJ.java:1777
        m = blitter.DIFFERENCE                                    # IJ.java:1778
    elif "zero" in m_str:                                         # IJ.java:1779
        m = blitter.COPY_ZERO_TRANSPARENT                        # IJ.java:1780
    elif m_str.startswith("tran"):                                # IJ.java:1781
        m = blitter.COPY_TRANSPARENT                              # IJ.java:1782
    elif m_str.startswith("and"):                                 # IJ.java:1783
        m = blitter.AND                                           # IJ.java:1784
    elif m_str.startswith("or"):                                  # IJ.java:1785
        m = blitter.OR                                            # IJ.java:1786
    elif m_str.startswith("xor"):                                 # IJ.java:1787
        m = blitter.XOR                                           # IJ.java:1788
    elif m_str.startswith("sub"):                                 # IJ.java:1789
        m = blitter.SUBTRACT                                      # IJ.java:1790
    elif m_str.startswith("add"):                                 # IJ.java:1791
        m = blitter.ADD                                           # IJ.java:1792
    elif m_str.startswith("div"):                                 # IJ.java:1793
        m = blitter.DIVIDE                                        # IJ.java:1794
    elif m_str.startswith("mul"):                                 # IJ.java:1795
        m = blitter.MULTIPLY                                      # IJ.java:1796
    elif m_str.startswith("min"):                                 # IJ.java:1797
        m = blitter.MIN                                           # IJ.java:1798
    elif m_str.startswith("max"):                                 # IJ.java:1799
        m = blitter.MAX                                           # IJ.java:1800
    return m                                                      # IJ.java:1801


def set_paste_mode(func) -> None:
    """`Functions.doFunction` `SET_PASTE_MODE` (`Functions.java:126`, `IJ.java:1766-1768`)."""
    from pyfiji.ij1 import roi as roi_module

    mode = func.get_string_arg()                                  # :126
    roi_module.set_paste_mode(string_to_paste_mode(mode))         # :126, IJ.java:1767


def beep(func) -> None:
    """`Functions.doFunction` `BEEP` (`Functions.java:102`)."""
    from pyfiji.ij1.ij import IJ

    func.interp.get_parens()                                      # :102
    IJ.beep()                                                     # :102


def do_command(func) -> None:
    """`Functions.doCommand()`, `Functions.java:5100-5105`."""
    from pyfiji.ij1 import executer

    arg = func.get_string_arg()                                   # :5101
    if arg == "Start Animation":                                  # :5102
        arg = "Start Animation [\\]"                              # :5103
    executer.do_command(arg)                                      # :5104


def auto_update(func) -> None:
    """`Functions.doFunction` `AUTO_UPDATE` (`Functions.java:123`)."""
    func.autoUpdate = _boolean_arg(func)                          # :123

