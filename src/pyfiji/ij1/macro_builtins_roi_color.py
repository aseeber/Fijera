"""TRANSCRIPTION — `ij/macro/Functions.java`, the `Roi.*`, `RoiManager.*`, `Image.*`, and `Color.*` namespaces.

Batch 27 (`B27-3`) transcription of the four remaining `VARIABLE_FUNCTIONS`
dispatchers (`Functions.java:7799-8480`) so every receiver in
`MacroConstants.VARIABLE_FUNCTIONS` (`Table`, `Roi`, `RoiManager`, `Property`,
`Image`, `Color`) is dispatched in `Functions.get_variable_function`.

Subcommands whose underlying backing field or operation is absent in ADR 0007
(`Roi.setMinStrokeWidth`, `Roi.getPointPosition`, `RoiManager.multiCrop`,
`RoiManager.restoreCentered` when no manager instance exists, `Roi.setGroup` /
`Roi.setDefaultGroup` for non-zero groups) raise `NotTranscribed` honestly by
name.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import java_math
from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.variable import Variable

#: `Functions.roiClipboard` (`Functions.java:54`) — shared across `Roi.copy` / `Roi.paste`.
_roi_clipboard = None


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
# Roi.* (`Functions.doRoi`, `Functions.java:7799-8126`)
# ---------------------------------------------------------------------------

def _parse_roi_properties(props_str: str | None) -> dict[str, str]:
    """Parse `Roi.properties` (`"key: value\\n"` lines) into a dict."""
    out: dict[str, str] = {}
    if not props_str:
        return out
    for raw_line in props_str.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        sep_idx = -1
        for i, ch in enumerate(line):
            if ch in (":", "="):
                sep_idx = i
                break
        if sep_idx == -1:
            out[line] = ""
        else:
            key = line[:sep_idx].strip()
            val = line[sep_idx + 1:].lstrip()
            out[key] = val
    return out


def _format_roi_properties(props: dict[str, str]) -> str | None:
    """Format a `Roi` property dict in `Roi.getProperties` (`Roi.java:2568-2576`) order."""
    if not props:
        return None
    return "".join(f"{k}: {props[k]}\n" for k in sorted(props))


def _get_roi_color(func):
    """`Functions.getRoiColor()`, `Functions.java:8050-8068`."""
    from pyfiji.ij1 import colors

    func.interp.get_left_paren()                                  # :8051
    if func.is_string_arg():                                      # :8052
        color = colors.decode(func.get_string(), None)            # :8053
        func.interp.get_right_paren()                             # :8054
        return color                                              # :8055
    r = _jint(func.interp.get_expression())                       # :8057
    if func.interp.next_token() == ord(')'):                      # :8058
        func.interp.get_right_paren()                             # :8059
        return ((r >> 16) & 0xFF, (r >> 8) & 0xFF, r & 0xFF)      # :8060
    g = _jint(func.get_next_arg())                                # :8062
    b = _jint(func.get_last_arg())                                # :8063
    r = 0 if r < 0 else (255 if r > 255 else r)                   # :8064-8065
    g = 0 if g < 0 else (255 if g > 255 else g)
    b = 0 if b < 0 else (255 if b > 255 else b)
    return (r, g, b)                                              # :8066


def _set_roi_group(r, group: int, imp=None) -> None:
    """`Roi.setGroup(int)`, `Roi.java:1888-1898`."""
    from pyfiji.ij1 import roi as roi_module

    if group < 0 or group > 255:                                  # :1889
        raise ValueError(f"Invalid group: {group}")               # :1890
    if group > 0:                                                 # :1891
        r.stroke_color = roi_module.get_group_color(group)        # :1892
    if group == 0 and r.group > 0:                                # :1893
        r.stroke_color = None                                     # :1894
    r.group = group                                               # :1895
    if imp is not None:                                           # :1896
        imp.draw()                                                # :1897


def _set_spline_anchors(func, imp, polyline: bool) -> None:
    """`Functions.setSplineAnchors(ImagePlus, boolean)`, `Functions.java:8106-8126`."""
    from pyfiji.ij1 import roi as roi_module

    x = func.get_first_array()                                    # :8107
    n = len(x)                                                    # :8108
    y = func.get_last_array()                                     # :8109
    if len(y) != n:                                               # :8110
        func.interp.error("Arrays are not the same length")       # :8111
    roi_type = roi_module.POLYLINE if polyline else roi_module.POLYGON  # :8119-8122
    r = roi_module.polygon_roi_from_points(
        [float(v) for v in x], [float(v) for v in y],
        roi_type, sub_pixel=True,
    )
    r.fit_spline()                                                # :8123
    imp.set_roi(r)                                                # :8124


def _get_spline_anchors(func, r) -> None:
    """`Functions.getSplineAnchors(Roi)`, `Functions.java:8084-8104`."""
    from pyfiji.ij1 import roi as roi_module

    x_var = func.get_first_array_variable()                       # :8085
    y_var = func.get_last_array_variable()                        # :8086
    poly_types = (
        roi_module.POLYGON, roi_module.FREEROI, roi_module.TRACED_ROI,
        roi_module.POLYLINE, roi_module.FREELINE, roi_module.ANGLE,
        roi_module.POINT,
    )
    if r.type in poly_types and r.xs:                             # :8089-8090
        xs = [float(v) for v in r.xs]
        ys = [float(v) for v in r.ys]
    else:                                                         # :8091-8092
        xs, ys = r.float_polygon()
    x_var.set_array([Variable(0, float(v), None) for v in xs])    # :8101
    y_var.set_array([Variable(0, float(v), None) for v in ys])    # :8102


def _get_contained_points(func, r) -> None:
    """`Functions.getContainedPoints(Roi)`, `Functions.java:8070-8082` & `Roi.java:762-780`."""
    from pyfiji.ij1 import roi as roi_module

    x_var = func.get_first_array_variable()                       # :8071
    y_var = func.get_last_array_variable()                        # :8072
    roi2 = r                                                      # Roi.java:763
    if r.is_line():                                               # Roi.java:764
        if r.stroke_width <= 1:                                   # Roi.java:765
            xs, ys = r.get_interpolated_polygon()                 # Roi.java:766
            x_var.set_array([Variable(0, float(v), None) for v in xs])
            y_var.set_array([Variable(0, float(v), None) for v in ys])
            return
        roi2 = roi_module.convert_line_to_area(r)                 # Roi.java:768
    if roi2 is None:
        x_var.set_array([])
        y_var.set_array([])
        return
    mask = roi_module.get_mask(roi2)                              # Roi.java:770
    bx, by, bw, bh = roi2.bounds_rect()                           # Roi.java:771
    xa: list[Variable] = []
    ya: list[Variable] = []
    for y in range(bh):                                           # Roi.java:773
        for x in range(bw):                                       # Roi.java:774
            if mask is None or mask[y, x] != 0:                   # Roi.java:775
                xa.append(Variable(0, float(bx + x), None))       # Roi.java:776
                ya.append(Variable(0, float(by + y), None))
    x_var.set_array(xa)                                           # :8080
    y_var.set_array(ya)                                           # :8081


def _get_feret_points(func, r, imp) -> None:
    """`Functions.getFeretPoints(Roi)`, `Functions.java:8009-8022`."""
    from pyfiji.ij1 import roi as roi_module

    x_var = func.get_first_array_variable()                       # :8010
    y_var = func.get_last_array_variable()                        # :8011
    feret_values = r.get_feret_values(imp=imp)                    # :8012
    if feret_values is None:
        x_var.set_array([])
        y_var.set_array([])
        return
    off = roi_module.FERET_ARRAY_POINTOFFSET
    xa = [Variable(0, float(feret_values[off + 2 * i]), None) for i in range(4)]      # :8015-8016
    ya = [Variable(0, float(feret_values[off + 2 * i + 1]), None) for i in range(4)]  # :8015-8017
    x_var.set_array(xa)                                           # :8019
    y_var.set_array(ya)                                           # :8020


def _set_roi_position(func, r) -> None:
    """`Functions.setRoiPosition(Roi)`, `Functions.java:7988-7998`."""
    channel = _jint(func.get_first_arg())                         # :7989
    if func.interp.next_token() == ord(')'):                      # :7990
        func.interp.get_right_paren()                             # :7991
        r.set_position(channel)                                   # :7992
        return                                                    # :7993
    slice_ = _jint(func.get_next_arg())                           # :7995
    frame = _jint(func.get_last_arg())                            # :7996
    r.set_position(channel, slice_, frame)                        # :7997


def _get_roi_position(func, r) -> None:
    """`Functions.getRoiPosition(Roi)`, `Functions.java:8000-8007`."""
    channel = func.get_first_variable()                           # :8001
    slice_ = func.get_next_variable()                             # :8002
    frame = func.get_last_variable()                              # :8003
    channel.set_value(float(r.c_position()))                      # :8004
    slice_.set_value(float(r.z_position()))                       # :8005
    frame.set_value(float(r.t_position()))                        # :8006


def do_roi(func) -> Variable | None:
    """`Functions.doRoi()`, `Functions.java:7799-7986` (`Roi.<member>`)."""
    global _roi_clipboard

    from pyfiji.ij1 import colors
    from pyfiji.ij1 import macro_builtins_image_io as img_io
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1 import roi_decoder, text_roi
    from pyfiji.ij1.interpreter import _to_lower_us

    func.interp.get_token()                                       # :7800
    if func.interp.token != ord('.'):                             # :7801
        func.interp.error("'.' expected")                         # :7802
    func.interp.get_token()                                       # :7803
    if func.interp.token not in (mc.WORD, mc.PREDEFINED_FUNCTION):  # :7804
        func.interp.error("Function name expected: ")             # :7805
    name = func.interp.tokenString                                # :7806

    if name == "getDefaultStrokeWidth":                           # :7807
        func.interp.get_parens()                                  # :7808
        return Variable(0, float(roi_module.get_default_stroke_width()), None)  # :7809
    if name == "setDefaultStrokeWidth":                           # :7810
        roi_module.set_default_stroke_width(func.get_arg())       # :7811
        return None                                               # :7812
    if name == "getDefaultGroup":                                 # :7813
        func.interp.get_parens()                                  # :7814
        return Variable(0, float(roi_module.get_default_group()), None)  # :7815
    if name == "setDefaultGroup":                                 # :7816
        roi_module.set_default_group(_jint(func.get_arg()))       # :7817
        return None                                               # :7818
    if name == "getGroupNames":                                   # :7819
        func.interp.get_parens()
        names = roi_module.get_group_names()                      # :7820
        return Variable(0, 0.0, names if names is not None else "")  # :7821
    if name == "setGroupNames":                                   # :7822
        roi_module.set_group_names(func.get_string_arg())         # :7823
        return None                                               # :7824
    if name == "getDefaultColor":                                 # :7825
        func.interp.get_parens()                                  # :7826
        color = roi_module.get_color()                            # :7827
        return Variable(0, 0.0, colors.color_to_string(color))    # :7828

    imp = func.get_image()                                        # :7830
    if name == "paste":                                           # :7831
        func.interp.get_parens()                                  # :7832
        if _roi_clipboard is not None:                            # :7834
            func.get_image().set_roi(_roi_clipboard.clone())      # :7835
        return None                                               # :7836
    if name == "setPolygonSplineAnchors":                         # :7837
        _set_spline_anchors(func, imp, False)                     # :7838
        return None
    if name == "setPolylineSplineAnchors":                        # :7839
        _set_spline_anchors(func, imp, True)                      # :7840
        return None
    if name in ("remove", "selectNone"):                          # :7841
        func.interp.get_parens()
        func.get_image().delete_roi()                             # :7842
        return None                                               # :7843

    r = imp.roi                                                   # :7845
    if name == "size":                                            # :7846
        func.interp.get_parens()                                  # :7847
        return Variable(0, float(r.size() if r is not None else 0), None)  # :7848
    if r is None:                                                 # :7850
        func.interp.error("No selection")                         # :7851

    if name == "contains":                                        # :7852
        x = _jround(func.get_first_arg())                         # :7853
        y = _jround(func.get_last_arg())                          # :7854
        return Variable(0, 1.0 if r.contains(x, y) else 0.0, None)  # :7855
    if name == "copy":                                            # :7856
        func.interp.get_parens()                                  # :7857
        copied = func.get_image().roi                             # :7858
        _roi_clipboard = copied.clone() if copied is not None else None  # :7860-7861
        return None                                               # :7862
    if name == "getBounds":                                       # :7863
        img_io.get_bounds(func, True)                             # :7864
        return None                                               # :7865
    if name == "getFloatBounds":                                  # :7866
        img_io.get_bounds(func, False)                            # :7867
        return None                                               # :7868
    if name == "getStrokeColor":                                  # :7869
        func.interp.get_parens()                                  # :7870
        return Variable(0, 0.0, colors.color_to_string(r.stroke_color))  # :7871-7872
    if name == "getFillColor":                                    # :7873
        func.interp.get_parens()                                  # :7874
        return Variable(0, 0.0, colors.color_to_string(r.fill_color))  # :7875-7876
    if name == "getCoordinates":                                  # :7877
        img_io.get_selection_coordinates(func)                    # :7878
        return None                                               # :7879
    if name == "getContainedPoints":                              # :7880
        _get_contained_points(func, r)                            # :7881
        return None                                               # :7882
    if name == "getName":                                         # :7883
        func.interp.get_parens()                                  # :7884
        roi_name = r.name                                         # :7885
        return Variable(0, 0.0, roi_name if roi_name is not None else "")  # :7886
    if name == "getGroup":                                        # :7887
        func.interp.get_parens()                                  # :7888
        return Variable(0, float(r.group), None)                  # :7889
    if name == "setGroup":                                        # :7890
        _set_roi_group(r, _jint(func.get_arg()), imp)             # :7891
        return None                                               # :7892
    if name == "getProperty":                                     # :7893
        key = func.get_string_arg()
        props = _parse_roi_properties(r.properties)
        return Variable(0, 0.0, props.get(key, ""))               # :7894-7895
    if name == "getProperties":                                   # :7896
        func.interp.get_parens()                                  # :7897
        props_str = r.properties                                  # :7898
        return Variable(0, 0.0, props_str if props_str is not None else "")  # :7899
    if name == "setFillColor":                                    # :7900
        r.set_fill_color(_get_roi_color(func))                    # :7901
        imp.draw()                                                # :7902
        return None                                               # :7903
    if name == "setAntiAlias":                                    # :7904
        r.anti_alias = _boolean_arg(func)                         # :7905
        imp.draw()                                                # :7906
        return None                                               # :7907
    if name == "move":                                            # :7908
        img_io.set_selection_location(func)                       # :7909
        return None                                               # :7910
    if name == "setName":                                         # :7911
        r.name = func.get_string_arg()                            # :7912
        return None                                               # :7913
    if name == "setStrokeColor":                                  # :7914
        r.stroke_color = _get_roi_color(func)                     # :7915
        imp.draw()                                                # :7916
        return None                                               # :7917
    if name == "setStrokeWidth":                                  # :7918
        r.set_stroke_width(func.get_arg(), imp)                   # :7919
        imp.draw()                                                # :7920
        return None                                               # :7921
    if name == "setMinStrokeWidth":                               # :7922
        func.get_arg()
        raise NotTranscribed(
            "Roi.setMinStrokeWidth(double) (Roi.java:2097-2099) — "
            "roi.Roi has no min_stroke_width field"
        )
    if name == "getStrokeWidth":                                  # :7925
        func.interp.get_parens()                                  # :7926
        return Variable(0, float(r.stroke_width), None)           # :7927
    if name == "setProperty":                                     # :7928
        value = "1"                                               # :7929
        func.interp.get_left_paren()                              # :7930
        key = func.get_string()                                   # :7931
        if " " in key:                                            # :7932
            func.interp.error("Keys contain a space")             # :7933
        if func.interp.next_token() == ord(','):                  # :7934
            func.interp.get_comma()                               # :7935
            value = func.get_string()                             # :7936
        func.interp.get_right_paren()                             # :7938
        props = _parse_roi_properties(r.properties)               # :7939
        if value is None or len(value) == 0:                      # Roi.java:2533-2534
            props.pop(key, None)
        else:                                                     # Roi.java:2535-2536
            props[key] = value
        r.properties = _format_roi_properties(props)
        return None                                               # :7940
    if name == "getType":                                         # :7941
        func.interp.get_parens()                                  # :7942
        roi_type = r.type_as_string()                             # :7943
        if roi_type == "Straight Line":                           # :7944
            roi_type = "Line"                                     # :7945
        return Variable(0, 0.0, _to_lower_us(roi_type))           # :7946
    if name == "getSplineAnchors":                                # :7947
        _get_spline_anchors(func, r)                              # :7948
        return None
    if name == "getFeretPoints":                                  # :7949
        _get_feret_points(func, r, imp)                           # :7950
        return None
    if name == "setPosition":                                     # :7951
        _set_roi_position(func, r)                                # :7952
        return None                                               # :7953
    if name == "getPosition":                                     # :7954
        _get_roi_position(func, r)                                # :7955
        return None                                               # :7956
    if name == "getPointPosition":                                # :7957
        if r.type != roi_module.POINT:                            # :7958
            func.interp.error("Point selection required")         # :7959
        _jint(func.get_arg())
        raise NotTranscribed(
            "PointRoi.getPointPosition(int) (PointRoi.java:744-749) — "
            "roi.Roi has no per-point positions[] array"
        )
    if name == "setFontSize":                                     # :7961
        size = _jint(func.get_arg())                              # :7963
        if r.subtype == roi_decoder.SUBTYPE_TEXT:                 # :7962
            fam, sty, _ = (
                r.text_font if r.text_font is not None
                else (text_roi.DEFAULT_FAMILY, text_roi.DEFAULT_STYLE, size)
            )
            r.text_font = (fam, sty, size)
        return None                                               # :7964
    if name == "setJustification":                                # :7965
        just_str = _to_lower_us(func.get_string_arg())            # :7968
        if r.subtype != roi_decoder.SUBTYPE_TEXT:                 # :7966
            return None                                           # :7967
        just = text_roi.LEFT                                      # :7969
        if just_str == "center":                                  # :7970
            just = text_roi.CENTER                                # :7971
        elif just_str == "right":                                 # :7972
            just = text_roi.RIGHT                                 # :7973
        r.justification = just                                    # :7974
        return None                                               # :7975
    if name == "setUnscalableStrokeWidth":                        # :7976
        r.set_stroke_width(func.get_arg(), imp)                   # :7977, Roi.java:2106
        r.scale_stroke_width = False                              # Roi.java:2107
        return None                                               # :7978
    if name == "translate":                                       # :7979
        r.translate(func.get_first_arg(), func.get_last_arg())    # :7980
        imp.draw()                                                # :7981
        return None                                               # :7982
    func.interp.error("Unrecognized Roi function")                # :7984
    return None                                                   # :7985


# ---------------------------------------------------------------------------
# RoiManager.* (`Functions.doRoiManager`, `Functions.java:8128-8218`)
# ---------------------------------------------------------------------------

def _set_roi_manager_position(func, rm) -> None:
    """`Functions.setRoiManagerPosition(RoiManager)`, `Functions.java:8208-8218`."""
    from pyfiji.ij1.window_manager import WindowManager

    channel = _jint(func.get_first_arg())                         # :8209
    if func.interp.next_token() == ord(')'):                      # :8210
        func.interp.get_right_paren()                             # :8211
        for i in rm.get_indexes():                                # :8212, RoiManager.java:1435-1443
            rm.get_roi(i).set_position(channel)
    else:
        slice_ = _jint(func.get_next_arg())                       # :8215
        frame = _jint(func.get_last_arg())                        # :8216
        for i in rm.get_indexes():                                # :8217, RoiManager.java:1446-1454
            rm.get_roi(i).set_position(channel, slice_, frame)
    imp = WindowManager.current_image                             # RoiManager.java:1441, :1452
    if imp is not None:
        imp.draw()


def do_roi_manager(func) -> Variable | None:
    """`Functions.doRoiManager()`, `Functions.java:8128-8206` (`RoiManager.<member>`)."""
    from pyfiji.ij1 import prefs, roi_rotator, roi_scaler
    from pyfiji.ij1 import roi_manager as rm_module
    from pyfiji.ij1.window_manager import WindowManager

    func.interp.get_token()                                       # :8129
    if func.interp.token != ord('.'):                             # :8130
        func.interp.error("'.' expected")                         # :8131
    func.interp.get_token()                                       # :8132
    if func.interp.token != mc.WORD:                              # :8133
        func.interp.error("Function name expected: ")             # :8134
    name = func.interp.tokenString                                # :8135

    if name == "associateROIsWithSlices":                         # :8136
        prefs.show_all_slice_only = _boolean_arg(func)            # :8137
        return None                                               # :8138
    if name == "restoreCentered":                                 # :8140
        centered = _boolean_arg(func)                             # :8141
        rm_inst = rm_module.get_instance2()
        if rm_inst is None:
            rm_inst = func.roiManager
        if rm_inst is None:
            raise NotTranscribed(
                "RoiManager.restoreCentered(boolean) (RoiManager.java:2821-2823) "
                "— roi_manager stores restore_centered per instance rather than as a module static"
            )
        rm_inst.restore_centered = centered
        return None                                               # :8142
    if name == "useNamesAsLabels":                                # :8144
        prefs.use_names_as_labels = _boolean_arg(func)            # :8145
        return None                                               # :8146

    rm = rm_module.get_instance2()                                # :8148
    if rm is None:
        rm = func.roiManager
    if rm is None:                                                # :8149
        func.interp.error("No ROI Manager")                       # :8150

    if name == "size":                                            # :8151
        func.interp.get_parens()                                  # :8152
        return Variable(0, float(rm.get_count()), None)           # :8153
    if name == "selected":                                        # :8154
        func.interp.get_parens()                                  # :8155
        return Variable(0, float(len(rm.get_selected_indexes())), None)  # :8156
    if name == "select":                                          # :8157
        rm.select(_jint(func.get_arg()))                          # :8158
        return None                                               # :8159
    if name == "selectByName":                                    # :8160
        rm.select(rm.get_index(func.get_string_arg()))            # :8161
        return None                                               # :8162
    if name == "setGroup":                                        # :8163
        group = _jint(func.get_arg())                             # :8164
        if group < 0 or group > 255:                              # :8165
            func.interp.error("Group out of range")               # :8166
        for idx in rm.get_indexes():                              # :8167, RoiManager.java:1424-1432
            _set_roi_group(rm.get_roi(idx), group)
        imp = WindowManager.current_image
        if imp is not None:
            imp.draw()
        return None                                               # :8168
    if name == "selectGroup":                                     # :8169
        group = _jint(func.get_arg())                             # :8170
        selected = [i for i in range(rm.get_count())              # RoiManager.java:2596-2607
                    if rm.get_roi(i).group == group]
        rm.set_selected_indexes(selected)
        return None                                               # :8171
    if name == "selectPosition":                                  # :8172
        c = _jint(func.get_first_arg())                           # :8173
        z = _jint(func.get_next_arg())
        t = _jint(func.get_last_arg())
        selected = []                                             # RoiManager.java:2610-2624
        for i in range(rm.get_count()):
            r = rm.get_roi(i)
            c2, z2, t2 = r.c_position(), r.z_position(), r.t_position()
            if (c != 0 and c == c2) or (z != 0 and z == z2) or (t != 0 and t == t2):
                selected.append(i)
        rm.set_selected_indexes(selected)
        return None                                               # :8174
    if name == "getName":                                         # :8175
        roi_name = rm.get_name(_jint(func.get_arg()))             # :8176
        return Variable(0, 0.0, roi_name if roi_name is not None else "")  # :8177
    if name == "getIndex":                                        # :8178
        return Variable(0, float(rm.get_index(func.get_string_arg())), None)  # :8179
    if name == "setPosition":                                     # :8180
        _set_roi_manager_position(func, rm)                       # :8181
        return None                                               # :8182
    if name == "multiCrop":                                       # :8183
        func.get_first_string()                                   # :8184
        func.get_last_string()
        raise NotTranscribed(
            "RoiManager.multiCrop(String, String) (RoiManager.java:1380-1421)"
        )
    if name == "scale":                                           # :8186
        xscale = func.get_first_arg()                             # :8187
        yscale = func.get_next_arg()
        centered = func.get_last_arg() == 1.0
        for idx in rm.get_indexes():                              # RoiManager.java:2427-2435
            rm.rois[idx] = roi_scaler.scale(rm.rois[idx], xscale, yscale, centered)
        rm.update_show_all()
        return None                                               # :8188
    if name == "rotate":                                          # :8189
        angle = func.get_first_arg()                              # :8190
        if func.interp.next_token() == ord(')'):                  # :8191
            func.interp.get_right_paren()                         # :8192
            xcenter = None
            ycenter = None
        else:
            xcenter = func.get_next_arg()                         # :8195
            ycenter = func.get_last_arg()
            if math.isnan(xcenter) or math.isnan(ycenter):
                xcenter = None
                ycenter = None
        for idx in rm.get_indexes():                              # :8193/:8195, RoiManager.java:2475-2489
            rm.rois[idx] = roi_rotator.rotate(rm.rois[idx], angle, xcenter, ycenter)
        rm.update_show_all()
        return None                                               # :8196
    if name == "translate":                                       # :8197
        rm.translate(func.get_first_arg(), func.get_last_arg())   # :8198
        return None                                               # :8199
    if name == "delete":                                          # :8200
        rm.delete_at(_jint(func.get_arg()))                       # :8201
        return None                                               # :8202
    func.interp.error("Unrecognized RoiManager function")         # :8204
    return None                                                   # :8205


# ---------------------------------------------------------------------------
# Image.* (`Functions.doImage`, `Functions.java:8353-8392`)
# ---------------------------------------------------------------------------

def _paste_at(imp, x: int, y: int, mode: str | None) -> None:
    """`ImagePlus.paste(int, int, String)`, `ImagePlus.java:3006-3025`."""
    from pyfiji.ij1 import blitter, image_plus, image_processor
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1.macro_builtins_image_io import string_to_paste_mode
    from pyfiji.ij1.plugin_filter_runner import _reset_outside_mask

    clipboard = image_plus.clipboard
    if clipboard is None:                                         # ImagePlus.java:3007
        return                                                    # ImagePlus.java:3008
    c_roi = clipboard.roi                                         # ImagePlus.java:3009
    non_rect = c_roi is not None and c_roi.type != roi_module.RECTANGLE  # ImagePlus.java:3010
    mask = roi_module.get_mask(c_roi) if non_rect else None
    ip = imp.processor()
    snapshot_pixels = None
    if non_rect:                                                  # ImagePlus.java:3011
        ip, snapshot_pixels = image_processor.snapshot(ip)        # ImagePlus.java:3012
    paste_mode = blitter.COPY if mode is None else string_to_paste_mode(mode)  # ImagePlus.java:3013-3016
    out = image_processor.copy_bits(ip, clipboard.processor(), x, y, paste_mode)  # ImagePlus.java:3017
    if non_rect and mask is not None:                             # ImagePlus.java:3019
        mh, mw = mask.shape
        r = (x, y, mw, mh)
        rect = image_processor.set_roi(out, r)                    # ImagePlus.java:3021
        clipped_mask = image_processor.set_roi_mask(out, r, mask)  # ImagePlus.java:3022
        if clipped_mask is not None:
            out = _reset_outside_mask(out, snapshot_pixels, rect, clipped_mask)  # ImagePlus.java:3023
    imp.plane()[...] = out.pixels
    if out.dmin is not None and out.dmax is not None:
        imp._store_range(out.dmin, out.dmax)


def _remove_scale(imp) -> None:
    """`ImagePlus.removeScale()`, `ImagePlus.java:2207-2216`."""
    cal = imp.calibration                                         # ImagePlus.java:2208
    cal.pixel_width = 1.0                                         # ImagePlus.java:2209
    cal.pixel_height = 1.0                                        # ImagePlus.java:2210
    cal.pixel_depth = 1.0                                         # ImagePlus.java:2211
    cal.set_unit("pixel")                                         # ImagePlus.java:2212
    if imp.get_window() is not None:                              # ImagePlus.java:2213-2214
        imp.repaint_window()                                      # ImagePlus.java:2215


def do_image(func) -> Variable | None:
    """`Functions.doImage()`, `Functions.java:8353-8392` (`Image.<member>`)."""
    func.interp.get_token()                                       # :8354
    if func.interp.token != ord('.'):                             # :8355
        func.interp.error("'.' expected")                         # :8356
    func.interp.get_token()                                       # :8357
    if func.interp.token not in (mc.WORD, mc.PREDEFINED_FUNCTION):  # :8358
        func.interp.error("Function name expected: ")             # :8359
    name = func.interp.tokenString                                # :8360
    imp = func.get_image()                                        # :8361

    if name == "width":                                           # :8362
        func.interp.get_parens()                                  # :8363
        return Variable(0, float(imp.width), None)                # :8364
    if name == "height":                                          # :8365
        func.interp.get_parens()                                  # :8366
        return Variable(0, float(imp.height), None)               # :8367
    if name == "copy":                                            # :8368
        func.interp.get_parens()                                  # :8369
        imp.copy()                                                # :8370
        return None                                               # :8371
    if name == "paste":                                           # :8372
        x = _jint(func.get_first_arg())                           # :8373
        y = _jint(func.get_next_arg())                            # :8374
        mode = None                                               # :8375
        if func.interp.next_token() == ord(','):                  # :8376
            mode = func.get_next_string()                         # :8377
        func.interp.get_right_paren()                             # :8378
        _paste_at(imp, x, y, mode)                                # :8379
        imp.update_and_draw()                                     # :8380
        return None                                               # :8381
    if name in ("title", "name"):                                 # :8382
        func.interp.get_parens()                                  # :8383
        return Variable(0, 0.0, imp.title)                        # :8384
    if name == "removeScale":                                     # :8385
        func.interp.get_parens()                                  # :8386
        _remove_scale(imp)                                        # :8387
        return None                                               # :8388
    func.interp.error("Unrecognized Image function")              # :8390
    return None                                                   # :8391


# ---------------------------------------------------------------------------
# Color.* (`Functions.doColor`, `Functions.java:8394-8469`)
# ---------------------------------------------------------------------------

def _set_foreground_or_background(func, foreground: bool) -> None:
    """`Functions.setForegroundOrBackground(boolean)`, `Functions.java:8451-8469`."""
    from pyfiji.ij1 import colors, toolbar

    func.interp.get_left_paren()                                  # :8452
    if func.is_string_arg():                                      # :8454
        arg = func.get_string()                                   # :8455
        func.interp.get_right_paren()                             # :8456
        color = colors.decode(arg, colors.BLACK)                  # :8457
    else:                                                         # :8458
        red = _jint(func.interp.get_expression())                 # :8459
        green = _jint(func.get_next_arg())                        # :8460
        blue = _jint(func.get_last_arg())                         # :8461
        color = colors.to_color(red, green, blue)                 # :8462
    if foreground:                                                # :8464
        toolbar.set_foreground_color(color)                       # :8465
    else:                                                         # :8466
        toolbar.set_background_color(color)                       # :8467


def do_color(func) -> Variable | None:
    """`Functions.doColor()`, `Functions.java:8394-8449` (`Color.<member>`)."""
    from pyfiji.ij1 import colors, toolbar

    func.interp.get_token()                                       # :8395
    if func.interp.token != ord('.'):                             # :8396
        func.interp.error("'.' expected")                         # :8397
    func.interp.get_token()                                       # :8398
    if func.interp.token not in (mc.WORD, mc.PREDEFINED_FUNCTION, mc.STRING_FUNCTION):  # :8399
        func.interp.error("Function name expected: ")             # :8400
    name = func.interp.tokenString                                # :8401

    if name == "set":                                             # :8402
        func.set_color()                                          # :8403
        return None                                               # :8404
    if name == "foreground":                                      # :8405
        func.interp.get_parens()                                  # :8406
        color = toolbar.get_foreground_color()                    # :8407
        return Variable(0, 0.0, colors.color_to_string(color))    # :8408
    if name == "background":                                      # :8409
        func.interp.get_parens()                                  # :8410
        color = toolbar.get_background_color()                    # :8411
        return Variable(0, 0.0, colors.color_to_string(color))    # :8412
    if name == "setForeground":                                   # :8413
        _set_foreground_or_background(func, True)                 # :8414
        return None
    if name == "setBackground":                                   # :8415
        _set_foreground_or_background(func, False)                # :8416
        return None
    if name == "setForegroundValue":                              # :8417
        toolbar.set_foreground_value(func.get_arg())              # :8418
        return None                                               # :8419
    if name == "setBackgroundValue":                              # :8420
        toolbar.set_background_value(func.get_arg())              # :8421
        return None                                               # :8422
    if name == "toString":                                        # :8423
        red = _jint(func.get_first_arg())                         # :8424
        green = _jint(func.get_next_arg())                        # :8425
        blue = _jint(func.get_last_arg())                         # :8426
        color = colors.to_color(red, green, blue)                 # :8427
        return Variable(0, 0.0, colors.color_to_string(color))    # :8428
    if name == "toArray":                                         # :8429
        color_str = func.get_string_arg()                         # :8430
        r, g, b = colors.decode(color_str, colors.BLACK)          # :8431
        arr = [
            Variable(0, float(r), None),                          # :8433
            Variable(0, float(g), None),                          # :8434
            Variable(0, float(b), None),                          # :8435
        ]
        return Variable(0, 0.0, None, arr)                        # :8436
    if name == "setLut":                                          # :8437
        func.set_lut()                                            # :8438
        return None                                               # :8439
    if name == "getLut":                                          # :8440
        func.get_lut()                                            # :8441
        return None                                               # :8442
    if name == "wavelengthToColor":                               # :8443
        c = colors.wavelength_to_color(func.get_arg())            # :8444
        return Variable(0, 0.0, colors.color_to_string(c))        # :8445
    func.interp.error("Unrecognized Color function")              # :8447
    return None                                                   # :8448
