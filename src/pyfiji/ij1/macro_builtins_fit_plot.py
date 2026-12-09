"""TRANSCRIPTION — ij/macro/Functions.java, the `Fit.*` and `Plot.*` macro namespaces.

Batch 29 (`B29-2`) and Batch 30 (`B30-1`) transcription of `Functions.fit()`
(`Functions.java:5900-6025`) and `Functions.doPlot()` (`Functions.java:2187-2733`),
together with the `Plot` helpers for `Plot.showValues`/`showValuesWithLabels`
(`Plot.java:3823-4015`, `PlotWindow.java:767-775`).

Every `Plot.*` macro subcommand is wired, `makeHighResolution` included
(`Functions.java:2666-2678` -> `Plot.make_high_resolution`). A scale whose product with
the plot's font size has no measured row in `glyph_pixels.txt` still raises from
`plot.sc_font` under `#18`, which is a *size* refusal and no longer a member refusal:
this module has no `NotTranscribed` of its own.
"""
from __future__ import annotations

import math
import re

import numpy as np

from pyfiji.ij1 import java_math
from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1.variable import Variable

#: `Functions.plotID` (`Functions.java:37`) — ID of the last shown `PlotWindow`.
_plot_id: int = 0


def reset_statics() -> None:
    """Reset module-level macro plot state (for test isolation)."""
    global _plot_id
    _plot_id = 0


def _jint(v: float) -> int:
    """`(int)aDouble` — Java narrowing cast via `java_math.cast_int`."""
    return java_math.cast_int(v)


# ---------------------------------------------------------------------------
# Fit.* (`Functions.fit`, `Functions.java:5900-6025`)
# ---------------------------------------------------------------------------

def do_fit(func) -> float:
    """`Functions.fit()`, `Functions.java:5900-5947` — `Fit.<member>`."""
    from pyfiji.ij1 import curve_fitter
    from pyfiji.ij1 import fitter as fitter_mod

    func.interp.get_token()                                       # :5901
    if func.interp.token != ord('.'):                             # :5902
        func.interp.error("'.' expected")                         # :5903
    func.interp.get_token()                                       # :5904
    if func.interp.token not in (mc.WORD, mc.ARRAY_FUNCTION):     # :5905
        func.interp.error("Function name expected: ")             # :5906
    if func.props is None:                                        # :5907
        func.props = {}                                           # :5908
    name = func.interp.tokenString                                # :5909
    if name == "doFit":                                           # :5910
        return _fit_curve(func, False)                            # :5911
    if name == "doWeightedFit":                                   # :5912
        return _fit_curve(func, True)                             # :5913
    if name == "getEquation":                                     # :5914
        return _get_equation(func)                                # :5915
    if name == "nEquations":                                      # :5916
        func.interp.get_parens()                                  # :5917
        return float(len(curve_fitter.FIT_LIST))                  # :5918
    if name == "showDialog":                                      # :5919
        func.interp.get_parens()
        func.showFitDialog = True                                 # :5920
        return float("nan")                                       # :5921
    if name == "logResults":                                      # :5922
        func.interp.get_parens()
        func.logFitResults = True                                 # :5923
        return float("nan")                                       # :5924
    if func.fitter is None:                                       # :5926
        func.interp.error("No fit")                               # :5927
    if name == "f":                                               # :5928
        return float(func.fitter.f(func.fitter.get_params(), func.get_arg()))  # :5929
    if name == "plot":                                            # :5930
        func.interp.get_parens()                                  # :5931
        fitter_mod.Fitter.plot(func.fitter)                       # :5932
        return float("nan")                                       # :5933
    if name == "nParams":                                         # :5934
        func.interp.get_parens()                                  # :5935
        return float(func.fitter.get_num_params())                # :5936
    if name == "p":                                               # :5937
        index = _jint(func.get_arg())                             # :5938
        func.check_index(index, 0, func.fitter.get_num_params() - 1)  # :5939
        p = func.fitter.get_params()                              # :5940
        return float(p[index]) if index < len(p) else float("nan")  # :5941
    if name == "rSquared":                                        # :5942
        func.interp.get_parens()                                  # :5943
        return float(func.fitter.get_r_squared())                 # :5944
    return float("nan")                                           # :5946


def _fit_curve(func, with_weights: bool) -> float:
    """`Functions.fitCurve(boolean)`, `Functions.java:5949-6005`."""
    from pyfiji.ij1 import curve_fitter
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.interpreter import _to_lower_us

    func.interp.get_left_paren()                                  # :5950
    fit = -1                                                      # :5951
    name = None                                                   # :5952
    initial_values = None                                         # :5953
    if func.is_string_arg():                                      # :5954
        name = func.get_string()                                  # :5955
        if "Math." not in name:                                   # :5956
            name = _to_lower_us(name)                             # :5957
        for i, item in enumerate(curve_fitter.FIT_LIST):          # :5958-5964
            if name == _to_lower_us(item):
                fit = i
                break
        is_custom = ("y=" in name) or ("y =" in name)             # :5965
        if fit == -1 and not is_custom:                           # :5966
            func.interp.error("Unrecognized fit")                 # :5967
    else:                                                         # :5968
        fit = _jint(func.interp.get_expression())                 # :5969
    x = func.get_next_array()                                     # :5970
    func.interp.get_comma()                                       # :5971
    y = func.get_numeric_array()                                  # :5972
    weights = None                                                # :5973
    if with_weights:                                              # :5974
        func.interp.get_comma()                                   # :5975
        weights = func.get_numeric_array()                        # :5976
    if func.interp.next_token() == ord(','):                      # :5978
        func.interp.get_comma()                                   # :5979
        initial_values = func.get_numeric_array()                 # :5980
    func.interp.get_right_paren()                                 # :5982
    if len(x) != len(y):                                          # :5983
        func.interp.error("Arrays not same length")               # :5984
    if len(x) == 0:                                               # :5985
        func.interp.error("Zero length array")                    # :5986
    fitter = curve_fitter.CurveFitter(x, y)                       # :5987
    func.fitter = fitter                                          # :5987
    if with_weights:                                              # :5988
        fitter.weights = np.asarray(weights, dtype=np.float64)    # :5989
    fitter.set_status_and_esc(None, True)                         # :5990
    if fit == -1 and name is not None:                            # :5991
        from pyfiji.ij1.interpreter import Interpreter

        instance = Interpreter.get_instance()                   # :5992
        params = fitter.do_custom_fit(                            # :5993
            name, initial_values, bool(func.showFitDialog)
        )
        Interpreter.instance = instance                           # :5994
        if params == 0:                                           # :5995
            func.interp.error("Invalid custom function")          # :5996
    else:                                                         # :5997
        fitter.do_fit(fit, bool(func.showFitDialog))              # :5998
    if func.logFitResults:                                        # :5999
        IJ.log(fitter.get_result_string())                        # :6000
        func.logFitResults = False                                # :6001
    func.showFitDialog = False                                    # :6003
    return float("nan")                                           # :6004


def _get_equation(func) -> float:
    """`Functions.getEquation()`, `Functions.java:6007-6025`."""
    from pyfiji.ij1 import curve_fitter

    index = _jint(func.get_first_arg())                           # :6008
    name = func.get_next_variable()                               # :6009
    formula = func.get_next_variable()                            # :6010
    macro_code = None                                             # :6011
    func.interp.get_token()                                       # :6012
    if func.interp.token == ord(','):                             # :6013
        macro_code = func.get_variable()                          # :6014
        func.interp.get_token()                                   # :6015
    if func.interp.token != ord(')'):                             # :6017
        func.interp.error("')' expected")                         # :6018
    func.check_index(index, 0, len(curve_fitter.FIT_LIST) - 1)    # :6019
    name.set_string(curve_fitter.FIT_LIST[index])                 # :6020
    formula.set_string(curve_fitter.F_LIST[index])                # :6021
    if macro_code is not None:                                    # :6022
        macro_code.set_string(curve_fitter.F_MACRO[index])        # :6023
    return float("nan")                                           # :6024


# ---------------------------------------------------------------------------
# Plot.* (`Functions.doPlot`, `Functions.java:2187-2733`)
# ---------------------------------------------------------------------------

def do_plot(func) -> float:
    """`Functions.doPlot()`, `Functions.java:2187-2339` — `Plot.<member>`."""
    from pyfiji.ij1 import plot as plot_mod

    func.interp.get_token()                                       # :2188
    if func.interp.token != ord('.'):                             # :2189
        func.interp.error("'.' expected")                         # :2190
    func.interp.get_token()                                       # :2191
    if func.interp.token not in (
        mc.WORD, mc.PREDEFINED_FUNCTION, mc.STRING_FUNCTION
    ):                                                            # :2192
        func.interp.error("Function name expected: ")             # :2193
    name = func.interp.tokenString                                # :2194
    if name == "create":                                          # :2195
        return _new_plot(func)                                    # :2196
    if name == "getValues":                                       # :2197
        return _get_plot_values(func)                             # :2198
    if name == "showValues":                                      # :2199
        return _show_plot_values(func, False)                     # :2200
    if name == "showValuesWithLabels":                            # :2201
        return _show_plot_values(func, True)                      # :2202
    current_plot = func.plot                                      # :2205
    if current_plot is None:                                      # :2206
        imp = func.get_image()                                    # :2207
        current_plot = imp.get_property(plot_mod.PROPERTY_KEY)    # :2207
        if current_plot is None:
            current_plot = imp.get_plot()
    if current_plot is None:                                      # :2208
        func.interp.error(
            "No plot window and no plot under construction"
        )                                                         # :2209
    if name == "setFrameSize":                                    # :2210
        current_plot.set_frame_size(
            _jint(func.get_first_arg()), _jint(func.get_last_arg())
        )                                                         # :2211
        return float("nan")                                       # :2212
    if name == "setLimits":                                       # :2213
        current_plot.set_limits(
            func.get_first_arg(), func.get_next_arg(),
            func.get_next_arg(), func.get_last_arg(),
        )                                                         # :2214
        return float("nan")                                       # :2215
    if name == "setLimitsToFit":                                  # :2216
        func.interp.get_parens()                                  # :2217
        current_plot.set_limits_to_fit(True)                      # :2218
        return float("nan")                                       # :2219
    if name == "setLogScaleX":                                    # :2220-2227
        if func.interp.next_next_token() == ord(')'):
            func.interp.get_parens()
            current_plot.set_axis_x_log(True)
        else:
            current_plot.set_axis_x_log(func.interp.get_boolean())
        current_plot.update_image()
        return float("nan")
    if name == "setLogScaleY":                                    # :2228-2235
        if func.interp.next_next_token() == ord(')'):
            func.interp.get_parens()
            current_plot.set_axis_y_log(True)
        else:
            current_plot.set_axis_y_log(func.interp.get_boolean())
        current_plot.update_image()
        return float("nan")
    if name == "getLimits":                                       # :2236
        return _get_plot_limits(func, current_plot)               # :2237
    if name == "freeze":                                          # :2238-2240
        current_plot.set_frozen(func.interp.get_boolean())
        return float("nan")
    if name == "removeNaNs":                                      # :2241-2244
        func.interp.get_parens()
        current_plot.remove_nans()
        return float("nan")
    if name in ("addLegend", "setLegend"):                        # :2245-2246
        return _add_plot_legend(func, current_plot)
    if name == "setStyle":                                        # :2247
        index = _jint(func.get_first_arg())                       # :2248
        if index < 0 or index >= len(current_plot.all_plot_objects):  # :2249
            func.interp.error("Index out of bounds")              # :2250
        current_plot.set_style(index, func.get_last_string())     # :2251
        if func.plot is None:                                     # :2252
            current_plot.update_image()                           # :2253
        return float("nan")                                       # :2254
    if name == "makeHighResolution":                              # :2255
        return _make_high_resolution(func, current_plot)          # :2256
    if name == "setColor":                                        # :2257
        return _set_plot_color(func, current_plot)                # :2258
    if name == "setBackgroundColor":                              # :2259-2260
        return _set_plot_background_color(func, current_plot)
    if name == "setFontSize":                                     # :2261-2262
        return _set_plot_font_size(func, current_plot, False)
    if name == "setAxisLabelSize":                                # :2263-2264
        return _set_plot_font_size(func, current_plot, True)
    if name == "setXYLabels":                                     # :2265
        current_plot.set_xy_labels(
            func.get_first_string(), func.get_last_string()
        )                                                         # :2266
        current_plot.update_image()                               # :2267
        return float("nan")                                       # :2268
    if name == "setFormatFlags":                                  # :2269-2270
        return _set_plot_format_flags(func, current_plot)
    if name == "useTemplate":                                     # :2271-2272
        return _from_plot(func, current_plot, "t")
    if name == "setOptions":                                      # :2273-2274
        return _set_plot_options(func, current_plot)
    if name == "addFromPlot":                                     # :2275-2276
        return _from_plot(func, current_plot, "a")
    if name == "getFrameBounds":                                  # :2277
        return _get_plot_frame_bounds(func, current_plot)         # :2278
    if name in ("objectCount", "getNumObjects"):                  # :2279
        func.interp.get_parens()
        return float(len(current_plot.all_plot_objects))          # :2280
    if name == "add":                                             # :2281
        return _add_to_plot(func, current_plot)                   # :2282
    if name == "replace":                                         # :2283-2284
        return _replace_plot(func, current_plot)
    if name in ("addText", "drawLabel"):                          # :2285
        return _add_plot_text(func, current_plot)                 # :2286
    if name == "enableLive":                                      # :2287
        return _enable_live_plot(func, current_plot)              # :2288
    if name == "update":                                          # :2289
        return _update_plot(func, current_plot)                   # :2290
    if func.plot is None:                                         # :2293
        func.interp.error("No plot defined")                      # :2294
    if name == "show":                                            # :2295
        return _show_plot(func)                                   # :2296
    if name == "drawLine":                                        # :2297
        return _draw_plot_line(func, False)                       # :2298
    if name == "drawNormalizedLine":                              # :2299
        return _draw_plot_line(func, True)                        # :2300
    if name == "drawVectors":                                     # :2301-2302
        return _draw_plot_vectors(func)
    if name == "drawShapes":                                      # :2303-2304
        return _draw_plot_shapes(func)
    if name == "drawGrid":                                        # :2305-2308
        func.interp.get_parens()
        func.plot.draw_shapes("redraw_grid", [])
        return float("nan")
    if name.startswith("setLineWidth"):                           # :2309
        func.plot.set_line_width(float(np.float32(func.get_arg())))  # :2310
        return float("nan")                                       # :2311
    if name.startswith("setJustification"):                       # :2312
        func.set_justification()                                  # :2313
        return float("nan")                                       # :2314
    if name == "addHistogram":                                    # :2315-2332
        func.interp.get_left_paren()
        arr_v = func.get_array()
        func.interp.get_comma()
        bin_width = func.interp.get_expression()
        bin_center = 0.0
        func.interp.get_token()
        if func.interp.token == ord(','):
            bin_center = func.interp.get_expression()
        else:
            func.interp.put_token_back()
        func.interp.get_right_paren()
        arr_d = [float(v.get_value()) for v in arr_v]
        func.plot.add_histogram(arr_d, bin_width, bin_center)
        return float("nan")
    if name == "appendToStack":                                   # :2333-2335
        func.interp.get_parens()
        func.plot.append_to_stack()
        return float("nan")
    func.interp.error("Unrecognized plot function")               # :2337
    return float("nan")                                           # :2338


def _get_plot_values(func) -> float:
    """`Functions.getPlotValues()`, `Functions.java:2348-2391`."""
    from pyfiji.ij1 import histogram_window
    from pyfiji.ij1 import plot as plot_mod
    from pyfiji.ij1 import plot_window

    xvar = func.get_first_array_variable()                        # :2349
    yvar = func.get_last_array_variable()                         # :2350
    xvalues = []                                                  # :2351
    yvalues = []                                                  # :2352
    imp = func.get_image()                                        # :2353
    win = imp.win                                                 # :2362
    if imp.get_property("XValues") is not None:                   # :2363
        xvalues = imp.get_property("XValues")                     # :2364
        yvalues = imp.get_property("YValues")                     # :2365
    elif win is not None and isinstance(win, plot_window.PlotWindow):  # :2366
        xv = win.plot.get_x_values()                              # :2368
        yv = win.plot.get_y_values()                              # :2369
        xvalues = [] if xv is None else xv
        yvalues = [] if yv is None else yv
    elif win is not None and isinstance(win, histogram_window.HistogramWindow):  # :2370
        n_bins = int(win.stats.n_bins)
        xvalues = [
            float(win.cal.get_c_value(win.stats.hist_min + i * win.stats.bin_size))
            for i in range(n_bins)
        ]                                                         # :2372-2375
        yvalues = [float(int(v)) for v in win.histogram]          # :2376-2379
    else:
        p = imp.get_property(plot_mod.PROPERTY_KEY)
        if p is None:
            p = imp.get_plot()
        if p is not None:
            xv = p.get_x_values()
            yv = p.get_y_values()
            xvalues = [] if xv is None else xv
            yvalues = [] if yv is None else yv
        else:
            func.interp.error("No plot or histogram window")      # :2381
    xa = [Variable(0, float(v), None) for v in xvalues]           # :2382-2385
    ya = [Variable(0, float(v), None) for v in yvalues]           # :2383-2387
    xvar.set_array(xa)                                            # :2388
    yvar.set_array(ya)                                            # :2389
    return float("nan")                                           # :2390


def _show_plot_values(func, use_labels: bool) -> float:
    """`Functions.showPlotValues(boolean)`, `Functions.java:2393-2412`."""
    from pyfiji.ij1 import plot as plot_mod
    from pyfiji.ij1 import plot_window

    title = "Results"                                             # :2394
    if func.interp.next_token() == ord('('):                      # :2395
        func.interp.get_left_paren()                              # :2396
        if func.interp.next_token() != ord(')'):                  # :2397
            title = func.get_string()                             # :2398
        func.interp.get_right_paren()                             # :2399
    func.interp.get_parens()                                      # :2401
    imp = func.get_image()                                        # :2402
    win = imp.win                                                 # :2403
    plot_obj = (
        win.plot
        if isinstance(win, plot_window.PlotWindow)
        else imp.get_plot()
    )                                                             # :2404
    if plot_obj is None:
        plot_obj = imp.get_property(plot_mod.PROPERTY_KEY)
    if plot_obj is not None:                                      # :2405
        rt = _get_plot_results_table(
            plot_obj, write_first_x_column=True, use_labels=use_labels
        )                                                         # :2406
        if rt is not None:
            rt.show(title)                                        # :2407
        return float("nan")                                       # :2408
    func.interp.error("No plot window")                           # :2410
    return float("nan")                                           # :2411


def _new_plot(func) -> float:
    """`Functions.newPlot()`, `Functions.java:2414-2434`."""
    from pyfiji.ij1 import plot as plot_mod

    title = func.get_first_string()                               # :2415
    x_label = func.get_next_string()                              # :2416
    y_label = func.get_next_string()                              # :2417
    if func.interp.next_token() == ord(')'):                      # :2419
        x = y = None                                              # :2420
    else:                                                         # :2421
        x = func.get_next_array()                                 # :2422
        if func.interp.next_token() == ord(')'):                  # :2423
            y = x                                                 # :2424
            x = [float(i) for i in range(len(y))]                 # :2425-2427
        else:                                                     # :2428
            y = func.get_next_array()                             # :2429
    func.interp.get_right_paren()                                 # :2431
    func.plot = plot_mod.Plot(title, x_label, y_label, x, y)      # :2432
    return float("nan")                                           # :2433


def _show_plot(func) -> float:
    """`Functions.showPlot()`, `Functions.java:2436-2445`."""
    global _plot_id

    if func.plot is not None:                                     # :2437
        plot_win = func.plot.show()                               # :2438
        if plot_win is not None:                                  # :2439
            _plot_id = plot_win.imp.id                            # :2440
    func.plot = None                                              # :2442
    func.interp.get_parens()                                      # :2443
    return float("nan")                                           # :2444


def _update_plot(func, the_plot) -> float:
    """`Functions.updatePlot(Plot)`, `Functions.java:2447-2463`."""
    global _plot_id
    from pyfiji.ij1 import window_manager

    if the_plot is func.plot:                                     # :2448
        plot_image = window_manager.WindowManager.get_image(_plot_id)  # :2449
        win = plot_image.win if plot_image is not None else None  # :2450
        if win is not None:                                       # :2451
            _draw_plot_into_window(win, plot_image, func.plot)    # :2452
        else:                                                     # :2453
            plot_win = func.plot.show()                           # :2454
            if plot_win is not None:                              # :2455
                _plot_id = plot_win.imp.id                        # :2456
    else:                                                         # :2458
        the_plot.update()                                         # :2459
    func.plot = None                                              # :2460
    func.interp.get_parens()                                      # :2461
    return float("nan")                                           # :2462


def _draw_plot_into_window(win, imp, plot_obj) -> None:
    """`PlotWindow.drawPlot(Plot)`, `PlotWindow.java:767-775`."""
    if hasattr(win, "draw_plot"):
        win.draw_plot(plot_obj)
        return
    win.plot = plot_obj                                           # :768
    if imp is not None:                                           # :769
        if hasattr(win, "canvas"):                                # :770
            win.canvas = plot_obj                                 # :771
        plane = plot_obj.get_processor()                          # :772
        imp.set_processor(None, plane.pixels, plane.image_type)   # :772
        plot_obj.set_image_plus(imp)                              # :773


def _add_plot_text(func, plot_obj) -> float:
    """`Functions.addPlotText(Plot)`, `Functions.java:2465-2472`."""
    text = func.get_first_string()                                # :2466
    x = func.get_next_arg()                                       # :2467
    y = func.get_last_arg()                                       # :2468
    plot_obj.set_justification(func.justification)                # :2469
    plot_obj.add_label(x, y, text)                                # :2470
    return float("nan")                                           # :2471


def _draw_plot_line(func, normalized: bool) -> float:
    """`Functions.drawPlotLine(boolean)`, `Functions.java:2474-2484`."""
    x1 = func.get_first_arg()                                     # :2475
    y1 = func.get_next_arg()                                      # :2476
    x2 = func.get_next_arg()                                      # :2477
    y2 = func.get_last_arg()                                      # :2478
    if normalized:                                                # :2479
        func.plot.draw_normalized_line(x1, y1, x2, y2)            # :2480
    else:                                                         # :2481
        func.plot.draw_line(x1, y1, x2, y2)                       # :2482
    return float("nan")                                           # :2483


def _set_plot_color(func, plot_obj) -> float:
    """`Functions.setPlotColor(Plot)`, `Functions.java:2552-2563`."""
    func.interp.get_left_paren()                                  # :2553
    color = func.get_color()                                      # :2554
    color2 = None                                                 # :2555
    if func.interp.next_token() != ord(')'):                      # :2556
        func.interp.get_comma()                                   # :2557
        color2 = func.get_color()                                 # :2558
    plot_obj.set_color(color, color2)                             # :2560
    func.interp.get_right_paren()                                 # :2561
    return float("nan")                                           # :2562


def _get_plot_limits(func, plot_obj) -> float:
    """`Functions.getPlotLimits(Plot)`, `Functions.java:2648-2655`."""
    limits = plot_obj.get_limits()                                # :2649
    func.get_first_variable().set_value(float(limits[0]))         # :2650
    func.get_next_variable().set_value(float(limits[1]))          # :2651
    func.get_next_variable().set_value(float(limits[2]))          # :2652
    func.get_last_variable().set_value(float(limits[3]))          # :2653
    return float("nan")                                           # :2654


def _get_plot_frame_bounds(func, plot_obj) -> float:
    """`Functions.getPlotFrameBounds(Plot)`, `Functions.java:2657-2664`."""
    x, y, width, height = plot_obj.get_drawing_frame()            # :2658
    func.get_first_variable().set_value(float(x))                 # :2659
    func.get_next_variable().set_value(float(y))                  # :2660
    func.get_next_variable().set_value(float(width))              # :2661
    func.get_last_variable().set_value(float(height))             # :2662
    return float("nan")                                           # :2663


def _make_high_resolution(func, plot_obj) -> float:
    """`Functions.makeHighResolution(Plot)`, `Functions.java:2666-2678`.

    The third argument is optional and is read as a *string of options*, not a boolean:
    only the substring `"disable"` is looked for, so `"disable antialiasing"` and
    `"DISABLED"` both turn antialiased text off and anything else leaves it on.
    `showIt` is hard-coded `true` at `:2676` — the macro call always opens a window.
    """
    title = func.get_first_string()                               # :2667
    scale = func.get_next_arg()                                   # :2668
    antialiased_text = True                                       # :2669
    if func.interp.next_token() != ord(')'):                      # :2670
        options = func.get_last_string().lower()                  # :2671
        if "disable" in options:                                  # :2672
            antialiased_text = False                              # :2673
    else:
        func.interp.get_right_paren()                             # :2675
    plot_obj.make_high_resolution(                                # :2676
        title, float(np.float32(scale)), antialiased_text, True)
    return float("nan")                                           # :2677


def _add_to_plot(func, current_plot) -> float:
    """`Functions.addToPlot(Plot)`, `Functions.java:2680-2715`."""
    from pyfiji.ij1 import plot as plot_mod

    shape = func.get_first_string()                               # :2681
    what = plot_mod.to_shape(shape)                               # :2682
    x = func.get_next_array()                                     # :2683
    error_bars = None                                             # :2685
    label = None                                                  # :2686
    if func.interp.next_token() == ord(')'):                      # :2687
        y = x                                                     # :2688
        x = [float(i) for i in range(len(y))]                     # :2689-2691
    else:                                                         # :2692
        func.interp.get_comma()                                   # :2693
        y = func.get_numeric_array()                              # :2694
        if func.interp.next_token() != ord(')'):                  # :2695
            func.interp.get_comma()                               # :2696
            if func.is_array_arg():                               # :2697
                error_bars = func.get_numeric_array()             # :2698
            else:                                                 # :2699
                label = func.get_string()                         # :2700
    func.interp.get_right_paren()                                 # :2703
    if what == -1:                                                # :2704-2705
        current_plot.add_error_bars(y)
    elif what == -2:                                              # :2706-2707
        current_plot.add_horizontal_error_bars(y)
    elif error_bars is not None:                                  # :2708
        current_plot.add_points(x, y, error_bars, what)           # :2709
    else:                                                         # :2710
        obj_label = shape[5:] if what == plot_mod.CUSTOM else None
        current_plot.add_points(x, y, None, what, obj_label)      # :2711
    if label is not None:                                         # :2712
        current_plot.set_label(-1, label)                         # :2713
    return float("nan")                                           # :2714


def _set_plot_options(func, plot_obj) -> float:                   # :2341-2346
    """`Functions.setPlotOptions(Plot)`, `Functions.java:2341-2346`."""
    plot_obj.set_options(func.get_string_arg())
    plot_obj.update_image()
    return float("nan")


def _draw_plot_vectors(func) -> float:                            # :2486-2493
    """`Functions.drawPlotVectors()`, `Functions.java:2486-2493`."""
    x1 = func.get_first_array()
    y1 = func.get_next_array()
    x2 = func.get_next_array()
    y2 = func.get_last_array()
    func.plot.draw_vectors(x1, y1, x2, y2)
    return float("nan")


def _draw_plot_shapes(func) -> float:                             # :2497-2550
    """`Functions.drawShapes()`, `Functions.java:2497-2550`."""
    type_str = func.get_first_string().lower()
    if "rectangles" in type_str:
        n_coords = 4
    elif "boxes" in type_str:
        n_coords = 6
    else:
        func.interp.error("Must contain 'rectangles' or 'boxes'")
        return float("nan")
    arr2d = None
    n_boxes = 0
    for jj in range(n_coords):
        func.interp.get_token()
        if func.interp.token == ord(','):
            if not func.is_array_arg():
                func.interp.put_token_back()
                arr = [func.get_next_arg()]
            else:
                func.interp.put_token_back()
                arr = func.get_next_array()
            n_boxes = len(arr)
            if jj > 0 and len(arr2d[0]) != n_boxes:
                func.interp.error(f"Arrays must have same length ({n_boxes})")
                return float("nan")
            if arr2d is None:
                arr2d = [[0.0] * n_boxes for _ in range(n_coords)]
            arr2d[jj] = list(arr)
    func.interp.get_right_paren()
    shape_data = []
    if arr2d is not None:
        for box in range(n_boxes):
            shape_data.append([float(arr2d[coord][box]) for coord in range(n_coords)])
    func.plot.draw_shapes(type_str, shape_data)
    return float("nan")


def _set_plot_background_color(func, plot_obj) -> float:          # :2565-2571
    """`Functions.setPlotBackgroundColor(Plot)`, `Functions.java:2565-2571`."""
    func.interp.get_left_paren()
    color = func.get_color()
    func.interp.get_right_paren()
    plot_obj.set_background_color(color)
    return float("nan")


def _set_plot_font_size(func, plot_obj, for_axis_labels: bool) -> float:  # :2573-2591
    """`Functions.setPlotFontSize(Plot, boolean)`, `Functions.java:2573-2591`."""
    size = float(np.float32(func.get_first_arg()))
    style = -1
    if func.interp.next_token() != ord(')'):
        options = func.get_next_string().lower()
        style = 0
        if "bold" in options:
            style |= 1
        if "ital" in options:
            style |= 2
    func.interp.get_right_paren()
    if for_axis_labels:
        plot_obj.set_axis_label_font(style, size)
    else:
        plot_obj.set_font(style, size)
    plot_obj.update_image()
    return float("nan")


def _set_plot_format_flags(func, plot_obj) -> float:              # :2593-2603
    """`Functions.setPlotFormatFlags(Plot)`, `Functions.java:2593-2603`."""
    flag_str = func.get_string_arg()
    try:
        flags = int(flag_str, 2)
    except ValueError:
        func.interp.error("Plot format flags not binary")
        return float("nan")
    plot_obj.set_format_flags(flags)
    plot_obj.update_image()
    return float("nan")


def _from_plot(func, plot_obj, typ: str) -> float:                # :2606-2633
    """`Functions.fromPlot(Plot, char)`, `Functions.java:2606-2633`."""
    from pyfiji.ij1 import plot as plot_mod
    from pyfiji.ij1.window_manager import WindowManager

    func.interp.get_left_paren()
    if func.is_string_arg():
        title = func.get_string()
        source_imp = WindowManager.get_image_by_title(title)
        if source_imp is None:
            func.interp.error(f'Image "{title}" not found')
    else:
        img_id = _jint(func.interp.get_expression())
        source_imp = WindowManager.get_image(img_id)
        if source_imp is None:
            func.interp.error(f"Image ID={img_id} not found")
    source_plot = source_imp.get_property(plot_mod.PROPERTY_KEY)
    if source_plot is None:
        source_plot = source_imp.get_plot()
    if source_plot is None:
        func.interp.error(f"No plot: {source_imp.title}")
    if typ == "a":
        obj_index = _jint(func.get_next_arg())
        if obj_index < 0 or obj_index >= len(source_plot.all_plot_objects):
            func.interp.error(
                f"Plot {source_imp.title} has {len(source_plot.all_plot_objects)} items, "
                f"no number {obj_index}"
            )
        plot_obj.add_object_from_plot(source_plot, obj_index)
        plot_obj.update_image()
    else:
        plot_obj.use_template(source_plot)
    func.interp.get_right_paren()
    return float("nan")


def _add_plot_legend(func, plot_obj) -> float:                    # :2635-2646
    """`Functions.addPlotLegend(Plot)`, `Functions.java:2635-2646`."""
    labels = func.get_first_string()
    options = "auto"
    if func.interp.next_token() != ord(')'):
        options = func.get_last_string()
    else:
        func.interp.get_right_paren()
    plot_obj.set_color((0, 0, 0))
    plot_obj.set_line_width(1)
    plot_obj.add_legend(labels, options)
    return float("nan")


def _replace_plot(func, plot_obj) -> float:                       # :2717-2724
    """`Functions.replacePlot(Plot)`, `Functions.java:2717-2724`."""
    index = _jint(func.get_first_arg())
    shape = func.get_next_string()
    x = func.get_next_array()
    y = func.get_last_array()
    plot_obj.replace(index, shape, x, y)
    return float("nan")


class _LivePlotListener:
    """`PlotWindow` live-plot `ImageListener` & `RoiListener` (`PlotWindow.java:789-893`)."""

    def __init__(self, pw, imp, plot_obj, plot_maker, src_imp):
        self.pw = pw
        self.imp = imp
        self.plot = plot_obj
        self.plot_maker = plot_maker
        self.src_imp = src_imp
        self.active = True

    def _refresh(self) -> None:
        from pyfiji.ij1 import plot as plot_mod

        if not self.active or self.plot_maker is None:
            return
        new_plot = self.plot_maker.get_plot()                     # :881
        if new_plot is not None and len(new_plot.all_plot_objects) > 0:  # :882
            flags = (
                self.plot.template_flags
                | plot_mod.COPY_SIZE
                | plot_mod.COPY_LABELS
                | plot_mod.COPY_AXIS_STYLE
                | plot_mod.COPY_CONTENTS_STYLE
                | plot_mod.COPY_LEGEND
                | plot_mod.COPY_EXTRA_OBJECTS
            )                                                     # :883-884
            new_plot.use_template(self.plot, flags)               # :883
            new_plot.set_plot_maker(self.plot_maker)              # :885
            self.plot = new_plot
            self.pw.plot = new_plot                               # :886
            if hasattr(self.pw, "canvas") and isinstance(self.pw.canvas, plot_mod.Plot):
                self.pw.canvas = new_plot                         # :887
            plane = new_plot.get_processor()                      # :888
            if plane is not None and self.imp is not None:        # :889
                self.imp.set_processor(None, plane.pixels, plane.image_type)  # :890
                new_plot.set_image_plus(self.imp)                 # :891
                self.imp.set_plot(new_plot)

    def roi_modified(self, img, _id: int) -> None:                # :848-854
        if img is self.src_imp:
            self._refresh()

    def image_opened(self, _imp) -> None:                         # :857-858
        pass

    def image_updated(self, imp) -> None:                         # :861-866
        if imp is self.src_imp:
            self._refresh()

    def image_closed(self, imp) -> None:                          # :869-875
        if imp is self.src_imp or imp is self.imp:
            self.disable()
            self.src_imp = None
            self.plot_maker = None

    def disable(self) -> None:                                    # :830-844
        from pyfiji.ij1 import image_plus, roi as roi_mod

        if not self.active:
            return
        self.active = False
        image_plus.remove_image_listener(self)                    # :837
        roi_mod.remove_roi_listener(self)                         # :838
        if getattr(self.pw, "_live_plot_listener", None) is self:
            self.pw._live_plot_listener = None


def _enable_live_plot_on_window(pw, plot_obj, imp, enable: bool) -> None:
    """`PlotWindow.enableLivePlot(boolean)`, `PlotWindow.java:791-844`."""
    from pyfiji.ij1 import image_plus, roi as roi_mod

    if plot_obj is None or plot_obj.plot_maker is None:           # :792
        return
    existing = getattr(pw, "_live_plot_listener", None)
    if enable and (existing is None or not existing.active):      # :794-795
        plot_maker = plot_obj.plot_maker                          # :809-810
        src_imp = (
            plot_maker.get_source_image()
            if hasattr(plot_maker, "get_source_image")
            else None
        )                                                         # :812
        if src_imp is None:                                       # :813-814
            return
        listener = _LivePlotListener(pw, imp, plot_obj, plot_maker, src_imp)
        pw._live_plot_listener = listener
        image_plus.add_image_listener(listener)                   # :822
        roi_mod.add_roi_listener(listener)                        # :823
    elif not enable and existing is not None and existing.active:  # :796-797
        existing.disable()


def _enable_live_plot(func, current_plot) -> float:               # :2726-2733
    """`Functions.enableLivePlot(Plot)`, `Functions.java:2726-2733`."""
    b = func.interp.get_boolean()                                 # :2727
    imp = current_plot.imp if current_plot.imp is not None else current_plot.get_image_plus()  # :2728
    pw = imp.win if imp is not None else None                     # :2729
    if pw is not None:                                            # :2730
        if hasattr(pw, "enable_live_plot"):
            pw.enable_live_plot(b)                                # :2731
        else:
            _enable_live_plot_on_window(pw, current_plot, imp, b)
    return float("nan")                                           # :2732


# ---------------------------------------------------------------------------
# Plot helpers (`Plot.java:3852-4015`)
# ---------------------------------------------------------------------------


def _replace_spaces_etc(s: str | None) -> str | None:
    """`Plot.replaceSpacesEtc(String)`, `Plot.java:3982-3987`."""
    if s is None:                                                 # :3983
        return None
    s = re.sub(r"[\s,]", "_", s.strip()).replace('"', "''")       # :3984
    if len(s) == 0:                                               # :3985
        return None
    return s                                                      # :3986


def _get_precision(values) -> int:
    """`Plot.getPrecision(float[])`, `Plot.java:3990-4015`."""
    from pyfiji.ij1 import analyzer, measurements
    from pyfiji.ij1 import plot as plot_mod

    set_digits = analyzer.get_precision()                         # :3991
    meas = analyzer.get_measurements()                            # :3992
    if (meas & measurements.SCIENTIFIC_NOTATION) != 0:            # :3993-3998
        if set_digits < 4:
            set_digits = 4
        return -set_digits
    all_integer = True                                            # :3999
    min_v = 3.4028235e38                                          # :4000
    max_v = -3.4028235e38                                         # :4000
    for val in values:                                            # :4001
        fv = float(np.float32(val))
        if not math.isnan(fv) and java_math.cast_int(fv) != fv:   # :4002
            all_integer = False                                   # :4003
            if fv < min_v:                                        # :4004
                min_v = fv
            if fv > max_v:                                        # :4005
                max_v = fv
    if all_integer:                                               # :4008
        return 0                                                  # :4009
    if (max_v - min_v) > 0:                                       # :4010
        digits = plot_mod.get_digits(
            min_v, 1e-5 * (max_v - min_v), 15, 0, n2=max_v
        )
    else:                                                         # :4011
        digits = plot_mod.get_digits(max_v, 1e-5 * abs(max_v), 15, 0)
    if set_digits > abs(digits):                                  # :4012
        digits = set_digits * (-1 if digits < 0 else 1)           # :4013
    return digits                                                 # :4014


def _add_to_lists(
    plot_obj,
    headings: list[str],
    data: list,
    plot_object,
    data_set_number: int,
    write_x: bool,
    write_y: bool,
    multiple_sets: bool,
    use_labels: bool,
) -> None:
    """`Plot.addToLists(...)`, `Plot.java:3920-3978`."""
    from pyfiji.ij1 import plot as plot_mod

    PlotObject = plot_mod.PlotObject
    obj_label = _replace_spaces_etc(plot_object.label) if use_labels else None  # :3922
    if write_x:                                                   # :3923
        label = None                                              # :3924
        if plot_object.type != PlotObject.ARROWS:                 # :3925
            plot_x_label = plot_obj.pp.x_label.label              # :3926
            if data_set_number == 0 and plot_x_label is not None:  # :3927
                if use_labels:                                    # :3928
                    label = _replace_spaces_etc(plot_x_label)     # :3929
                elif plot_x_label.startswith(" ") and plot_x_label.endswith(" "):  # :3930
                    label = plot_x_label[1:-1]                    # :3931
            elif obj_label is not None and data_set_number > 0:   # :3932
                label = "X_" + obj_label                          # :3933
            if label is not None and label in headings:           # :3934
                label = None                                      # :3935
        if label is None:                                         # :3937
            label = "XStart" if plot_object.type == PlotObject.ARROWS else "X"  # :3938
            if multiple_sets:                                     # :3939
                label += str(data_set_number)
        headings.append(label)                                    # :3941
        data.append(plot_object.x_values)                         # :3942
    if write_y:                                                   # :3944
        label = None                                              # :3945
        if plot_object.type != PlotObject.ARROWS:                 # :3946
            plot_y_label = plot_obj.pp.y_label.label              # :3947
            if data_set_number == 0 and plot_y_label is not None:  # :3948
                if use_labels and obj_label is None:              # :3949
                    label = _replace_spaces_etc(plot_y_label)     # :3950
                elif plot_y_label.startswith(" ") and plot_y_label.endswith(" "):  # :3951
                    label = plot_y_label[1:-1]                    # :3952
            if obj_label is not None:                             # :3954
                label = obj_label                                 # :3955
            if label is not None and label in headings:           # :3956
                label = None                                      # :3957
        if label is None:                                         # :3959
            label = "YStart" if plot_object.type == PlotObject.ARROWS else "Y"  # :3960
            if multiple_sets:                                     # :3961
                label += str(data_set_number)
        headings.append(label)                                    # :3963
        data.append(plot_object.y_values)                         # :3964
    if plot_object.x_e_values is not None:                        # :3966
        label = "XEnd" if plot_object.type == PlotObject.ARROWS else "XERR"  # :3967
        if multiple_sets:                                         # :3968
            label += str(data_set_number)
        headings.append(label)                                    # :3969
        data.append(plot_object.x_e_values)                       # :3970
    if plot_object.y_e_values is not None:                        # :3972
        label = "YEnd" if plot_object.type == PlotObject.ARROWS else "ERR"  # :3973
        if multiple_sets:                                         # :3974
            label += str(data_set_number)
        headings.append(label)                                    # :3975
        data.append(plot_object.y_e_values)                       # :3976


def _get_plot_results_table(
    plot_obj, write_first_x_column: bool = True, use_labels: bool = False
):
    """`Plot.getResultsTable(boolean, boolean)`, `Plot.java:3852-3913`."""
    from pyfiji.ij1 import plot as plot_mod
    from pyfiji.ij1.results_table import ResultsTable

    PlotObject = plot_mod.PlotObject
    rt = ResultsTable()                                           # :3853
    n_data_sets = 0                                               # :3855
    table_length = 0                                              # :3856
    for obj in plot_obj.all_plot_objects:                         # :3857
        if obj.x_values is not None:                              # :3858
            n_data_sets += 1                                      # :3859
            table_length = max(table_length, len(obj.x_values))   # :3860
    if n_data_sets == 0:                                          # :3862
        return None                                               # :3863
    headings: list[str] = []                                      # :3865
    data: list = []                                               # :3866
    data_set_number = 0                                           # :3867
    arrows_number = 0                                             # :3868
    first_xy = None                                               # :3869
    all_same_length = True                                        # :3870
    for obj in plot_obj.all_plot_objects:                         # :3871
        if obj.type == PlotObject.XY_DATA:                        # :3872
            if first_xy is not None and len(first_xy.x_values) != len(obj.x_values):  # :3873
                all_same_length = False                           # :3874
                break                                             # :3875
            if first_xy is None:                                  # :3877
                first_xy = obj                                    # :3878
    first_xy = None                                               # :3881
    for obj in plot_obj.all_plot_objects:                         # :3882
        if obj.type == PlotObject.XY_DATA:                        # :3883
            same_x = (
                first_xy is not None
                and all_same_length
                and np.array_equal(first_xy.x_values, obj.x_values)
            )                                                     # :3884
            same_xy = same_x and np.array_equal(first_xy.y_values, obj.y_values)  # :3885
            write_x = write_first_x_column if first_xy is None else (not same_x)  # :3886
            _add_to_lists(
                plot_obj, headings, data, obj, data_set_number,
                write_x, not same_xy, n_data_sets > 1, use_labels,
            )                                                     # :3887
            if first_xy is None:                                  # :3888
                first_xy = obj                                    # :3889
            data_set_number += 1                                  # :3890
        elif obj.type == PlotObject.ARROWS:                       # :3891
            _add_to_lists(
                plot_obj, headings, data, obj, arrows_number,
                True, True, n_data_sets > 1, False,
            )                                                     # :3892
            arrows_number += 1                                    # :3893
    n_columns = len(headings)                                     # :3897
    for line in range(table_length):                              # :3898
        for col in range(n_columns):                              # :3899
            heading = headings[col]                               # :3900
            values = data[col]                                    # :3901
            if line < len(values):                                # :3902
                rt.set_value(heading, line, float(values[line]))  # :3903
            else:                                                 # :3904
                rt.set_value(heading, line, "")                   # :3905
    last_col = rt.get_last_column() + 1                           # :3909
    for i in range(last_col):                                     # :3910
        col_vals = rt.get_column(i)
        if col_vals is not None:
            rt.set_decimal_places(i, _get_precision(col_vals))    # :3911
    return rt                                                     # :3912
