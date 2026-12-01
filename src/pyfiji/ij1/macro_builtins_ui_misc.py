"""TRANSCRIPTION — `ij/macro/Functions.java`'s UI, dialog, selection, key, coord & `eval` built-ins.

Batch 28 (`B28-2`) transcription of the 24 remaining core IJ1 macro built-ins
across three bands in `Functions.java`:

* `PREDEFINED_FUNCTION` (`doFunction`, 15): `makeText`, `makeArrow`,
  `makeRotatedRectangle`, `setZCoordinate`, `setLocation`, `getLocationAndSize`,
  `showMessage`, `showMessageWithCancel`, `showText`, `waitForUser`,
  `restorePreviousTool`, `setKeyDown`, `getLine`, `getCursorLoc`,
  `getDisplayedArea`
* `NUMERIC_FUNCTION` (`getFunctionValue`, 8): `getNumber`, `getBoolean`,
  `getZoom`, `isKeyDown`, `screenWidth`, `screenHeight`, `toolID`,
  `getStringWidth`
* `STRING_FUNCTION` (`getStringFunction`, 1): `eval` (`Functions.runMacro(true)`)
"""
from __future__ import annotations

from pyfiji.ij1 import java_math
from pyfiji.ij1.shortfall import NotTranscribed

#: Headless / test seam for `waitForUser` (`Functions.java:5672-5696`).
#: When set, called as `wait_for_user_listener(title, text) -> bool | None`;
#: returning truthy indicates Cancel / Escape.
wait_for_user_listener = None

#: In-process modifier key state updated by `setKeyDown` (`Functions.java:2990-3015`)
#: and queried by `isKeyDown` (`Functions.java:3767-3776`) alongside `IJ` key readers.
_KEY_STATE: dict[str, bool] = {
    "alt": False,
    "shift": False,
    "control": False,
    "space": False,
}


def _reset_key_state() -> None:
    """Reset module-level macro key state (for test isolation)."""
    for k in _KEY_STATE:
        _KEY_STATE[k] = False


def _jint(v: float) -> int:
    """`(int)aDouble` — Java narrowing cast via `java_math.cast_int`."""
    return java_math.cast_int(v)


def _macro_dialog_title(func) -> str:
    """`interp.macroName` with trailing `' Options'` stripped (`Functions.java:1377-1379`)."""
    title = func.interp.macroName if func.interp.macroName is not None else ""
    if title.endswith(" Options"):
        title = title[:-8]
    return title


# ---------------------------------------------------------------------------
# Selection & coordinate statements (`makeText`, `makeArrow`, `makeRotatedRectangle`,
# `setZCoordinate`, `getLine`, `getCursorLoc`, `getDisplayedArea`)
# ---------------------------------------------------------------------------

def make_text(func) -> None:
    """`Functions.makeText()`, `Functions.java:5867-5880`."""
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1 import roi_decoder, text_roi
    from pyfiji.ij1.functions import _FONT_STYLES

    text = func.get_first_string()                                # :5868
    x = _jint(func.get_next_arg())                                # :5869
    y = _jint(func.get_last_arg())                                # :5870
    imp = func.get_image()                                        # :5871
    font = func.font                                              # :5872
    null_font = font is None                                      # :5873
    if null_font:                                                 # :5874
        family, style_idx, size = ("SansSerif", 0, 12)            # :5875, ImageProcessor.java:1409-1410
    else:
        family, style_idx, size = font
    style_name = _FONT_STYLES[style_idx]
    bx, by, bw, bh = text_roi.update_bounds(                      # TextRoi.java:73, :112
        x, y, 1, 1, text, size,
        style=style_name, family=family, justification=text_roi.LEFT,
    )
    anti_alias = (
        text_roi.is_antialiased() if null_font                    # TextRoi.java:108
        else bool(func.antialiasedText)                           # :5878
    )
    r = roi_module.Roi(
        bx, by, bw, bh,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text=text,
        text_font=(family, style_name, size),
        justification=text_roi.LEFT,
        angle=0.0,
        anti_alias=anti_alias,
    )
    imp.set_roi(r)                                                # :5879


def make_arrow(func) -> None:
    """`Functions.makeArrow()`, `Functions.java:851-863` & `Arrow.java:36-39, :329-347`."""
    from pyfiji.ij1 import arrow as arrow_module
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1 import roi_decoder
    from pyfiji.ij1.interpreter import _to_lower_us

    options = ""                                                  # :852
    x1 = func.get_first_arg()                                     # :853
    y1 = func.get_next_arg()                                      # :854
    x2 = func.get_next_arg()                                      # :855
    y2 = func.get_next_arg()                                      # :856
    if func.interp.next_token() == ord(','):                      # :857
        options = func.get_next_string()                          # :858
    func.interp.get_right_paren()                                 # :859

    opt = _to_lower_us(options)                                   # Arrow.java:330
    style = arrow_module.FILLED                                   # Arrow.java:331
    if "notched" in opt:                                          # Arrow.java:332
        style = arrow_module.NOTCHED                              # Arrow.java:333
    elif "open" in opt:                                           # Arrow.java:334
        style = arrow_module.OPEN                                 # Arrow.java:335
    elif "headless" in opt:                                       # Arrow.java:336
        style = arrow_module.HEADLESS                             # Arrow.java:337
    elif "bar" in opt:                                            # Arrow.java:338
        style = arrow_module.BAR                                  # Arrow.java:339
    double_headed = "double" in opt                               # Arrow.java:342
    head_size = arrow_module.DEFAULT_HEAD_SIZE                    # Arrow.java:23
    if "small" in opt:                                            # Arrow.java:343
        head_size = 5.0                                           # Arrow.java:344
    elif "large" in opt:                                          # Arrow.java:345
        head_size = 15.0                                          # Arrow.java:346
    stroke_width = 2.0                                            # Arrow.java:38
    box = arrow_module.bounds(
        x1, y1, x2, y2, style, head_size, stroke_width, double_headed,
    )
    r = roi_module.Roi(
        *box,
        type=roi_module.LINE,
        bounds=(float(x1), float(y1), float(x2), float(y2)),
        stroke_width=stroke_width,
        scale_stroke_width=True,
        sub_pixel=True,
        subtype=roi_decoder.SUBTYPE_ARROW,
    )
    func.get_image().set_roi(r)                                   # :862


def make_rotated_rectangle(func) -> None:
    """`Functions.makeRotatedRectangle()`, `Functions.java:904-907`."""
    from pyfiji.ij1 import roi as roi_module

    imp = func.get_image()                                        # :905
    x1 = func.get_first_arg()                                     # :905
    y1 = func.get_next_arg()                                      # :905
    x2 = func.get_next_arg()                                      # :905
    y2 = func.get_next_arg()                                      # :905
    width = func.get_last_arg()                                   # :905
    imp.set_roi(roi_module.make_rotated_rect_roi(x1, y1, x2, y2, width))  # :905
    func.reset_image()                                            # :906


def set_z_coordinate(func) -> None:
    """`Functions.setZCoordinate()`, `Functions.java:1006-1015`."""
    z = _jint(func.get_arg())                                     # :1007
    n = z + 1                                                     # :1008
    imp = func.get_image()                                        # :1009
    size = imp.stack_size()                                       # :1011
    if z < 0 or z >= size:                                        # :1012
        func.interp.error(f"Z coordinate ({z}) is out of 0-{size - 1} range")  # :1013
    func._default_ip = (imp, n)                                   # :1014


def get_line(func) -> None:
    """`Functions.getLine()`, `Functions.java:1887-1905`."""
    from pyfiji.ij1 import roi as roi_module

    vx1 = func.get_first_variable()                               # :1888
    vy1 = func.get_next_variable()                                # :1889
    vx2 = func.get_next_variable()                                # :1890
    vy2 = func.get_next_variable()                                # :1891
    line_width = func.get_last_variable()                         # :1892
    imp = func.get_image()                                        # :1893
    x1 = y1 = x2 = y2 = -1.0                                      # :1894
    r = imp.roi                                                   # :1895
    if r is not None and r.type == roi_module.LINE:               # :1896
        if r.bounds is not None:
            x1, y1, x2, y2 = (float(v) for v in r.bounds)         # :1898
        else:
            x1, y1 = float(r.x), float(r.y)
            x2, y2 = float(r.x + r.width), float(r.y + r.height)
    vx1.set_value(x1)                                             # :1900
    vy1.set_value(y1)                                             # :1901
    vx2.set_value(x2)                                             # :1902
    vy2.set_value(y2)                                             # :1903
    line_width.set_value(float(r.stroke_width) if r is not None else 1.0)  # :1904


def get_cursor_loc(func) -> None:
    """`Functions.getCursorLoc()`, `Functions.java:1871-1885`."""
    x_var = func.get_first_variable()                             # :1872
    y_var = func.get_next_variable()                              # :1873
    z_var = func.get_next_variable()                              # :1874
    flags_var = func.get_last_variable()                          # :1875
    imp = func.get_image()                                        # :1876
    ic = imp.get_canvas()                                         # :1877
    if ic is None:                                                # :1878
        return
    px, py = ic.get_cursor_loc()                                  # :1879
    x_var.set_value(float(px))                                    # :1880
    y_var.set_value(float(py))                                    # :1881
    z_var.set_value(float(imp.current_slice - 1))                 # :1882
    r = imp.roi                                                   # :1883
    if callable(getattr(ic, "get_modifiers", None)):
        mods = int(ic.get_modifiers())
    else:
        mods = int(getattr(ic, "flags", 0))
    roi_flag = 32 if (r is not None and r.contains(px, py)) else 0
    flags_var.set_value(float(mods + roi_flag))                   # :1884


def get_displayed_area(func) -> None:
    """`Functions.getDisplayedArea()`, `Functions.java:7700-7713`."""
    x_var = func.get_first_variable()                             # :7701
    y_var = func.get_next_variable()                              # :7702
    w_var = func.get_next_variable()                              # :7703
    h_var = func.get_last_variable()                              # :7704
    imp = func.get_image()                                        # :7705
    ic = imp.get_canvas()                                         # :7706
    if ic is None:                                                # :7707
        return
    rx, ry, rw, rh = ic.get_src_rect()                            # :7708
    x_var.set_value(float(rx))                                    # :7709
    y_var.set_value(float(ry))                                    # :7710
    w_var.set_value(float(rw))                                    # :7711
    h_var.set_value(float(rh))                                    # :7712


# ---------------------------------------------------------------------------
# Window, UI & key statements (`setLocation`, `getLocationAndSize`, `showMessage`,
# `showMessageWithCancel`, `showText`, `waitForUser`, `restorePreviousTool`, `setKeyDown`)
# ---------------------------------------------------------------------------

def set_location(func) -> None:
    """`Functions.setLocation()`, `Functions.java:3520-3539`."""
    from pyfiji.ij1.window_manager import WindowManager

    x = _jint(func.get_first_arg())                               # :3521
    y = _jint(func.get_next_arg())                                # :3522
    width = 0                                                     # :3523
    height = 0
    if func.interp.next_token() == ord(','):                      # :3524
        width = _jint(func.get_next_arg())                        # :3525
        height = _jint(func.get_next_arg())                       # :3526
    func.interp.get_right_paren()                                 # :3528
    if width == 0 and height == 0:                                # :3529
        win = WindowManager.get_active_window()                   # :3530
        if win is not None:                                       # :3531
            set_loc = getattr(win, "set_location", None)
            if callable(set_loc):
                set_loc(x, y)                                     # :3532
            elif callable(getattr(win, "move", None)):
                win.move(x, y)
    else:                                                         # :3533
        imp = func.get_image()                                    # :3534
        win = imp.get_window()                                    # :3535
        if win is not None:                                       # :3536
            set_ls = getattr(win, "set_location_and_size", None)
            if callable(set_ls):
                set_ls(x, y, width, height)                       # :3537
            else:
                win.set_bounds(x, y, width, height)               # ImageWindow.java:728
                ic = win.get_canvas()
                if ic is not None and callable(getattr(ic, "fit_to_window", None)):
                    ic.fit_to_window()                            # ImageWindow.java:729
                if callable(getattr(win, "pack", None)):
                    win.pack()                                    # ImageWindow.java:730


def get_location_and_size(func) -> None:
    """`Functions.getLocationAndSize()`, `Functions.java:3979-3996`."""
    v1 = func.get_first_variable()                                # :3980
    v2 = func.get_next_variable()                                 # :3981
    v3 = func.get_next_variable()                                 # :3982
    v4 = func.get_last_variable()                                 # :3983
    imp = func.get_image()                                        # :3984
    x = y = w = h = 0                                             # :3985
    win = imp.get_window()                                        # :3986
    if win is not None:                                           # :3987
        x, y, w, h = win.bounds()                                 # :3988-3990
    v1.set_value(float(x))                                        # :3992
    v2.set_value(float(y))                                        # :3993
    v3.set_value(float(w))                                        # :3994
    v4.set_value(float(h))                                        # :3995


def show_message(func, with_cancel: bool) -> None:
    """`Functions.showMessage(boolean)`, `Functions.java:1814-1834`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import MacroCanceled

    func.interp.get_left_paren()                                  # :1816
    title = func.get_string()                                     # :1817
    if func.interp.next_token() == ord(','):                      # :1818
        func.interp.get_comma()                                   # :1819
        message = func.get_string()                               # :1820
    else:                                                         # :1821
        message = title                                           # :1822
        title = ""                                                # :1823
    func.interp.get_right_paren()                                 # :1825
    if with_cancel:                                               # :1826
        rtn = IJ.show_message_with_cancel(title, message)         # :1827
        if not rtn:                                               # :1828
            func.interp.finish_up()                               # :1829
            raise MacroCanceled()                                 # :1830
    else:                                                         # :1832
        IJ.show_message(title, message)                           # :1833


def show_text(func) -> None:
    """`Functions.showText()`, `Functions.java:4809-4835`."""
    from pyfiji.ij1 import macro_builtins_str_math as str_math

    str_math.show_text(func)


def wait_for_user(func) -> None:
    """`Functions.waitForUser()`, `Functions.java:5672-5696`."""
    from pyfiji.ij1 import generic_dialog, macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import MacroCanceled
    from pyfiji.ij1.non_blocking_generic_dialog import NonBlockingGenericDialog

    IJ.wait(50)                                                   # :5673
    title = "Action Required"                                     # :5676
    text = '   Click "OK" to continue     '                        # :5677
    if func.interp.next_token() == ord('('):                      # :5678
        title = func.get_first_string()                           # :5679
        if func.interp.next_token() == ord(','):                  # :5680
            text = func.get_last_string()                         # :5681
        else:                                                     # :5682
            text = title                                          # :5683
            title = "Action Required"                             # :5684
            func.interp.get_right_paren()                         # :5685
    if wait_for_user_listener is not None:
        esc = bool(wait_for_user_listener(title, text))
    elif generic_dialog.show_listener is not None or macro.get_options() is not None:
        gd = NonBlockingGenericDialog(title)
        gd.add_message(text)
        gd.show_dialog()
        esc = gd.was_canceled
    else:
        if not IJ._has_application():
            IJ.show_message(title, text)
        esc = False
    if esc or IJ.escape_pressed():                                # :5694
        raise MacroCanceled()                                     # :5695


def restore_previous_tool(func) -> None:
    """`Functions.restorePreviousTool()`, `Functions.java:3959-3963`."""
    from pyfiji.ij1 import toolbar

    func.interp.get_parens()                                      # :3960
    toolbar._set_tool2(toolbar._previous_tool)                    # :3962, Toolbar.java:1433


def set_key_down(func) -> None:
    """`Functions.setKeyDown()`, `Functions.java:2990-3015`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import _to_lower_us

    keys = _to_lower_us(func.get_string_arg())                    # :2991-2992
    func.altKeyDown = "alt" in keys                               # :2993
    _KEY_STATE["alt"] = func.altKeyDown                           # :2994-2997
    func.shiftKeyDown = "shift" in keys                           # :2998
    _KEY_STATE["shift"] = func.shiftKeyDown                       # :2999-3002
    _KEY_STATE["control"] = "control" in keys                     # :3003-3007
    _KEY_STATE["space"] = keys == "space"                         # :3008-3011
    if "esc" in keys:                                             # :3012
        IJ.set_escape_pressed()                                   # :3013, :3020


# ---------------------------------------------------------------------------
# Numeric built-ins (`getNumber`, `getBoolean`, `getZoom`, `isKeyDown`,
# `screenWidth`, `screenHeight`, `toolID`, `getStringWidth`)
# ---------------------------------------------------------------------------

def get_number(func) -> float:
    """`Functions.getNumber()`, `Functions.java:1374-1393`."""
    from pyfiji.ij1.generic_dialog import GenericDialog

    prompt = func.get_first_string()                              # :1375
    default_value = func.get_last_arg()                           # :1376
    title = _macro_dialog_title(func)                             # :1377-1379
    gd = GenericDialog(title)                                     # :1380
    decimal_places = 0 if _jint(default_value) == default_value else 2  # :1381
    gd.add_numeric_field(prompt, default_value, decimal_places)   # :1382
    gd.show_dialog()                                              # :1383
    if gd.was_canceled:                                           # :1384
        func.interp.done = True                                   # :1385
        return float(default_value)                               # :1386
    v = gd.get_next_number()                                      # :1388
    if gd.invalid_number:                                         # :1389
        return float(default_value)                               # :1390
    return float(v)                                               # :1392


def get_boolean(func) -> float:
    """`Functions.getBoolean()`, `Functions.java:1395-1416`."""
    from pyfiji.ij1.yes_no_cancel_dialog import YesNoCancelDialog

    func.interp.get_left_paren()                                  # :1396
    prompt = func.get_string()                                    # :1397
    yes_button = "  Yes  "                                        # :1398
    no_button = "  No  "                                          # :1399
    if func.interp.next_token() == ord(','):                      # :1400
        yes_button = func.get_next_string()                       # :1401
        no_button = func.get_next_string()                        # :1402
    func.interp.get_right_paren()                                 # :1404
    title = _macro_dialog_title(func)                             # :1405-1407
    d = YesNoCancelDialog(None, title, prompt, yes_button, no_button)  # :1408
    if d.cancel_pressed:                                          # :1409
        func.interp.done = True                                   # :1410
        return 0.0                                                # :1411
    if d.yes_pressed:                                             # :1412
        return 1.0                                                # :1413
    return 0.0                                                    # :1415


def get_zoom(func) -> float:
    """`Functions.getZoom()`, `Functions.java:3599-3607`."""
    func.interp.get_parens()                                      # :3600
    imp = func.get_image()                                        # :3601
    ic = imp.get_canvas()                                         # :3602
    if ic is None:                                                # :3603
        func.interp.error("Image not displayed")                  # :3604
        return 0.0
    return float(ic.get_magnification())                          # :3606


def is_key_down(func) -> float:
    """`Functions.isKeyDown()`, `Functions.java:3767-3776`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import _to_lower_us

    key = _to_lower_us(func.get_string_arg())                     # :3769
    if "alt" in key:                                              # :3770
        return 1.0 if (_KEY_STATE["alt"] or IJ.alt_key_down()) else 0.0
    if "shift" in key:                                            # :3771
        return 1.0 if (_KEY_STATE["shift"] or IJ.shift_key_down()) else 0.0
    if "space" in key:                                            # :3772
        return 1.0 if (_KEY_STATE["space"] or IJ.space_bar_down()) else 0.0
    if "control" in key:                                          # :3773
        return 1.0 if _KEY_STATE["control"] else 0.0
    func.interp.error("Invalid key")                              # :3774
    return 0.0


def get_screen_dimension(func, is_width: bool) -> float:
    """`Functions.getScreenDimension(int)`, `Functions.java:3828-3835` & `GUI.java:81-82`."""
    from pyfiji.ij1 import gui

    func.interp.get_parens()                                      # :3829
    if gui.screen_bounds_listener is not None:                    # :3830
        _, _, w, h = gui.screen_bounds()
    else:                                                         # GUI.java:81-82
        w, h = 0, 0
    return float(w if is_width else h)                            # :3831-3834


def tool_id(func) -> float:
    """`Functions.getFunctionValue` `TOOL_ID` arm (`Functions.java:235`)."""
    from pyfiji.ij1 import toolbar

    func.interp.get_parens()                                      # :235
    return float(toolbar.get_tool_id())                           # :235


def get_string_width(func) -> float:
    """`Functions.getStringWidth()`, `Functions.java:5703-5708`."""
    from pyfiji.ij1 import fonts, image_processor
    from pyfiji.ij1.functions import _FONT_STYLES

    func.reset_image()                                            # :5704
    plane = func._get_plane()                                     # :5705
    family, style_idx, size = func._apply_font()                  # :5706
    text = func.get_string_arg()                                  # :5707
    resolved = fonts.resolve_family(family)
    if resolved not in fonts.SANS_EQUIVALENT_FAMILIES:
        raise NotTranscribed(
            f"font_advances.txt / glyph_ink.txt for family {family!r} "
            f"(resolved {resolved!r}) in getStringWidth (Functions.java:5703-5708)"
        )
    style_name = _FONT_STYLES[style_idx]
    return float(image_processor.get_string_width(plane, text, size, style=style_name))


# ---------------------------------------------------------------------------
# String built-in (`eval`)
# ---------------------------------------------------------------------------

def eval_macro(func) -> str:
    """`Functions.runMacro(boolean)` (`eval=true`), `Functions.java:3778-3798`."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.macro_runner import Macro_Runner

    func.interp.get_left_paren()                                  # :3779
    name = func.get_string()                                      # :3780
    arg = None                                                    # :3781
    if func.interp.next_token() == ord(','):                      # :3782
        func.interp.get_comma()                                   # :3783
        arg = func.get_string()                                   # :3784
    func.interp.get_right_paren()                                 # :3786
    if arg is not None and name in ("script", "js"):              # :3788
        raise NotTranscribed(
            "Macro_Runner.runJavaScript (Macro_Runner.java:245-265) via "
            f"eval({name!r}, ...) (Functions.java:3789) — PyFiji has no JavaScript engine"
        )
    if arg is not None and name == "bsh":                         # :3790
        raise NotTranscribed(
            "Macro_Runner.runBeanShell (Macro_Runner.java:293-306) via "
            "eval('bsh', ...) (Functions.java:3791) — PyFiji has no BeanShell engine"
        )
    if arg is not None and name == "python":                      # :3792
        out = Macro_Runner.run_python(arg, "")                    # :3793
        return out if out is not None else ""
    out = IJ.run_macro(name, arg)                                 # :3795
    return out if out is not None else ""
