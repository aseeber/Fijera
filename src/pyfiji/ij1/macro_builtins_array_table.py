"""TRANSCRIPTION — `ij/macro/Functions.java`'s `Array.*`, `Table.*`, Results, and `File.*` built-ins.

Batch 6 (`B6-2`) extraction from `Functions.java` (and its collaborators `Tools.java`,
`MaximumFinder.java`, `ResultsTable.java`, `IJ.java`) so `ij1/functions.py` stays small at
the dispatchers.

Covers:
  * `Array.*` (`Functions.doArray`, `:6079-6644`)
  * `Table.*` (`Functions.doTable`, `:7222-7688`) with a headless-safe named-table registry
    when `text_window.show_listener` is unset
  * Results functions: `setResult`, `updateResults`, `getResultsCount` / `nResults`,
    `getResult`, `getResultString`, `getResultLabel` (`:1220-1372`, `:1461-1464`)
  * `File.*` (`Functions.doFile`, `:4340-4442`)
"""
from __future__ import annotations

import math
import os
import pathlib
import re
import shutil
from datetime import datetime

from pyfiji.ij1 import java_math, macro_constants as mc
from pyfiji.ij1.variable import STRING as VAR_STRING, VALUE as VAR_VALUE, Variable

# ---------------------------------------------------------------------------
# Shared Variable / sorting / formatting helpers
# ---------------------------------------------------------------------------

def _jint(v: float) -> int:
    """`(int)aDouble` — Java narrowing cast via `java_math.cast_int`."""
    return java_math.cast_int(v)


def _clone_var(v: Variable) -> Variable:
    """`Variable.clone()`, `Variable.java:142-145`."""
    out = Variable(v.symTabIndex, v._value, v._str, v._array)
    out._arraySize = v._arraySize
    return out


def _double_sort_key(x: float):
    """Java `Double.compare` / `Arrays.sort(double[])` total order (`-0.0 < +0.0`, `NaN` last)."""
    if math.isnan(x):
        return (1, 0.0, 0)
    neg_zero = x == 0.0 and math.copysign(1.0, x) < 0.0
    return (0, x, -1 if neg_zero else 1)


def _rank_doubles(values: list[float]) -> list[int]:
    """`Tools.rank(double[])`, `Tools.java:285-302`."""
    return sorted(range(len(values)), key=lambda i: _double_sort_key(values[i]))


def _rank_strings(data: list[str]) -> list[int]:
    """`Tools.rank(String[])`, `Tools.java:305-319` (`compareToIgnoreCase`)."""
    return sorted(range(len(data)), key=lambda i: data[i].upper().lower())


def _join_array(a: list[Variable], delimiter: str) -> str:
    """`Functions.joinArray(Variable[], String)`, `Functions.java:5021-5038`."""
    from pyfiji.ij1 import ij as ij_module, results_table

    parts = []
    for elem in a:                                                # :5024-5036
        s = elem.get_string()                                     # :5025
        if s is None:                                             # :5026
            v = elem.get_value()                                  # :5027
            if java_math.cast_int(v) == v:                        # :5028
                s = ij_module.d2s(v, 0)                           # :5029
            else:
                s = results_table.d2s(v, 4)                       # :5031
        parts.append(s)                                           # :5033
    return delimiter.join(parts)


# ---------------------------------------------------------------------------
# `Array.*`, `Functions.java:6079-6644`
# ---------------------------------------------------------------------------

def do_array(func) -> list[Variable] | None:
    """`Functions.doArray()`, `Functions.java:6079-6132`."""
    func.interp.get_token()                                       # :6080
    if func.interp.token != ord('.'):                             # :6081
        func.interp.error("'.' expected")                         # :6082
    func.interp.get_token()                                       # :6083
    if func.interp.token not in (
        mc.WORD, mc.PREDEFINED_FUNCTION, mc.STRING_FUNCTION
    ):                                                            # :6084
        func.interp.error("Function name expected: ")             # :6085
    name = func.interp.tokenString                                # :6086
    if name == "copy":                                            # :6087-6088
        return _copy_array(func)
    if name == "trim":                                            # :6089-6090
        return _trim_array(func)
    if name == "sort":                                            # :6091-6092
        return _sort_array(func)
    if name == "rankPositions":                                   # :6093-6094
        return _get_rank_positions(func)
    if name == "getStatistics":                                   # :6095-6096
        return _get_array_statistics(func)
    if name in ("sequence", "getSequence"):                       # :6097-6098
        return _get_sequence(func)
    if name == "fill":                                            # :6099-6100
        return _fill_array(func)
    if name in ("reverse", "invert"):                             # :6101-6102
        return _reverse_array(func)
    if name == "concat":                                          # :6103-6104
        return _concat_array(func)
    if name == "slice":                                           # :6105-6106
        return _slice_array(func)
    if name == "print":                                           # :6107-6108
        return _print_array(func)
    if name == "resample":                                        # :6109-6110
        return _resample_array(func)
    if name == "findMaxima":                                      # :6111-6112
        return _find_array_maxima(func, False)
    if name == "findMinima":                                      # :6113-6114
        return _find_array_maxima(func, True)
    if name == "show":                                            # :6115-6116
        return _show_array(func)
    if name == "fourier":                                         # :6117-6118
        return _fourier_array(func)
    if name == "getVertexAngles":                                 # :6119-6120
        return _get_vertex_angles(func)
    if name == "rotate":                                          # :6121-6122
        return _rotate_array(func)
    if name in ("deleteValue", "delete"):                         # :6123-6124
        return _delete_array_value(func)
    if name == "deleteIndex":                                     # :6125-6126
        return _delete_array_index(func)
    if name == "filter":                                          # :6127-6128
        return _filter_array(func)
    func.interp.error("Unrecognized Array function")              # :6130
    return None


def _filter_array(func) -> list[Variable]:
    """`Functions.filterArray()`, `Functions.java:6134-6152`."""
    out: list[Variable] = []                                      # :6135
    func.interp.get_left_paren()                                  # :6136
    a1 = func.get_array()                                         # :6137
    filt = func.get_last_string()                                 # :6138
    is_regex = filt.startswith("(") and filt.endswith(")")        # :6143
    for elem in a1:                                               # :6139-6150
        s = elem.get_string()                                     # :6140
        if s is not None:                                         # :6142
            if is_regex:                                          # :6143-6144
                # `FolderOpener.containsRegex(str, filter, false)` (`FolderOpener.java:695`):
                # `name.replaceAll(regex, "").length() != name.length()`
                try:
                    contains = len(re.sub(filt, "", s)) != len(s)
                except re.error:
                    contains = True
            else:
                contains = filt in s                              # :6146
            if contains:                                          # :6147-6148
                out.append(elem)
    return out                                                    # :6151


def _delete_array_index(func) -> list[Variable]:
    """`Functions.deleteArrayIndex()`, `Functions.java:6154-6167`."""
    func.interp.get_left_paren()                                  # :6155
    arr1 = func.get_array()                                       # :6156
    index = _jint(func.get_last_arg())                            # :6157
    func.check_index(index, 0, len(arr1) - 1)                     # :6158
    return [_clone_var(v) for i, v in enumerate(arr1) if i != index]  # :6160-6166


def _delete_array_value(func) -> list[Variable]:
    """`Functions.deleteArrayValue()`, `Functions.java:6169-6203`."""
    func.interp.get_left_paren()                                  # :6170
    arr1 = func.get_array()                                       # :6171
    value = float("inf")                                          # :6172 (Double.MAX_VALUE sentinel)
    string_value = None                                           # :6173
    func.interp.get_comma()                                       # :6174
    if func.is_string_arg():                                      # :6175
        string_value = func.get_string()                          # :6176
    else:
        value = func.interp.get_expression()                      # :6178
    func.interp.get_right_paren()                                 # :6179
    out: list[Variable] = []                                      # :6181
    for elem in arr1:                                             # :6183-6198
        vtype = elem.get_type()                                   # :6184
        remove = False                                            # :6185
        if string_value is not None:                              # :6186
            if vtype == VAR_STRING:                               # :6187
                remove = (string_value == elem.get_string())      # :6188-6189
        elif vtype == VAR_VALUE:                                  # :6191
            val = elem.get_value()                                # :6192
            remove = (val == value) or (math.isnan(val) and math.isnan(value))  # :6193-6194
        if not remove:                                            # :6196-6197
            out.append(_clone_var(elem))
    return out                                                    # :6199-6202


def _fourier_array(func) -> list[Variable]:
    """`Functions.fourierArray()`, `Functions.java:6205-6232`."""
    import numpy as np

    from pyfiji.ij1 import fht as fht_module, image_processor
    from pyfiji.ij1.image_plus import GRAY32
    from pyfiji.ij1.interpreter import _to_lower_us

    func.interp.get_left_paren()                                  # :6206
    a = func.get_array()                                          # :6207
    window_type = fht_module.NO_WINDOW                            # :6208
    if func.interp.next_token() == ord(','):                      # :6209
        func.interp.get_comma()                                   # :6210
        window_s = _to_lower_us(func.get_string())                # :6211
        if window_s == "hamming":                                 # :6212-6213
            window_type = fht_module.HAMMING
        elif window_s.startswith("hann"):                         # :6214-6215
            window_type = fht_module.HANN
        elif window_s.startswith("flat"):                         # :6216-6217
            window_type = fht_module.FLATTOP
        elif not window_s.startswith("no"):                       # :6218-6219
            func.interp.error(f"Invalid Fourier window '{window_type}'")
    func.interp.get_right_paren()                                 # :6221
    data = [float(v.get_value()) for v in a]                      # :6223-6225
    dummy_plane = image_processor.Plane(np.zeros((1, 1), dtype=np.float32), GRAY32)
    result = fht_module.FHT(dummy_plane).fourier_1d(data, window_type)  # :6226
    return [Variable(0, float(x), None) for x in result]          # :6227-6231


def _print_array(func) -> None:
    """`Functions.printArray()`, `Functions.java:6234-6249`."""
    prefix = None                                                 # :6235
    func.interp.get_left_paren()                                  # :6236
    if not func.is_array_arg() and func.is_string_arg():          # :6237
        prefix = func.get_string()                                # :6238
        func.interp.get_comma()                                   # :6239
    a = func.get_array()                                          # :6241
    func.interp.get_right_paren()                                 # :6242
    text = _join_array(a, ", ")                                   # :6243-6244
    if prefix is not None:                                        # :6245
        text = prefix + " " + text                                # :6246
    func.interp.log(text)                                         # :6247
    return None                                                   # :6248


def _concat_array(func) -> list[Variable]:
    """`Functions.concatArray()`, `Functions.java:6251-6282`."""
    func.interp.get_left_paren()                                  # :6252
    out: list[Variable] = []                                      # :6253
    while True:                                                   # :6255-6274
        if func.is_array_arg():                                   # :6256
            a = func.get_array()                                  # :6257
            for elem in a:                                        # :6258-6261
                out.append(_clone_var(elem))
        elif func.is_string_arg():                                # :6262
            v = Variable()                                        # :6263
            v.set_string(func.get_string())                       # :6264
            out.append(v)                                         # :6265
        else:                                                     # :6267
            v = Variable()                                        # :6268
            v.set_value(func.interp.get_expression())             # :6269
            out.append(v)                                         # :6270
        func.interp.get_token()                                   # :6273
        if func.interp.token != ord(','):                         # :6274
            break
    return out                                                    # :6275-6281


def _slice_array(func) -> list[Variable]:
    """`Functions.sliceArray()`, `Functions.java:6284-6305`."""
    func.interp.get_left_paren()                                  # :6285
    a = func.get_array()                                          # :6286
    length = len(a)                                               # :6287
    i1 = _jint(func.get_next_arg())                               # :6288
    i2 = length                                                   # :6289
    if func.interp.next_token() == ord(','):                      # :6290
        func.interp.get_comma()                                   # :6291
        i2 = _jint(func.interp.get_expression())                  # :6292
    if i1 < 0:                                                    # :6294
        func.interp.error("Invalid argument")                     # :6295
    if i2 > length:                                               # :6296
        i2 = length
    len2 = i2 - i1                                                # :6297
    if len2 < 0:                                                  # :6298
        len2 = 0
    if len2 > length:                                             # :6299
        len2 = length
    func.interp.get_right_paren()                                 # :6300
    return [_clone_var(a[i1 + i]) for i in range(len2)]           # :6301-6304


def _copy_array(func) -> list[Variable]:
    """`Functions.copyArray()`, `Functions.java:6307-6312`."""
    func.interp.get_left_paren()                                  # :6308
    a = func.get_array()                                          # :6309
    func.interp.get_right_paren()                                 # :6310
    return [_clone_var(v) for v in a]                             # :6311


def _trim_array(func) -> list[Variable]:
    """`Functions.trimArray()`, `Functions.java:6321-6332`."""
    func.interp.get_left_paren()                                  # :6322
    a1 = func.get_array()                                         # :6323
    length = len(a1)                                              # :6324
    size = _jint(func.get_last_arg())                             # :6325
    if size < 0:                                                  # :6326
        size = 0
    if size > length:                                             # :6327
        size = length
    return [_clone_var(a1[i]) for i in range(size)]               # :6328-6331


def _sort_array(func) -> list[Variable]:
    """`Functions.sortArray()`, `Functions.java:6334-6383`."""
    func.interp.get_left_paren()                                  # :6335
    a = func.get_array()                                          # :6336
    multiple_arrays = func.interp.next_token() == ord(',')        # :6337
    indexes: list[int] | None = None                              # :6338
    length = len(a)                                               # :6339
    n_numbers = sum(1 for v in a if v.get_string() is None)       # :6340-6343
    if n_numbers == length:                                       # :6344
        d = [v.get_value() for v in a]                            # :6345-6347
        if multiple_arrays:                                       # :6348
            indexes = _rank_doubles(d)                            # :6349
        d.sort(key=_double_sort_key)                              # :6350
        for i in range(length):                                   # :6351-6352
            a[i].set_value(d[i])
    elif n_numbers == 0:                                          # :6353
        s = [v.get_string() for v in a]                           # :6354-6356
        if multiple_arrays:                                       # :6357
            indexes = _rank_strings(s)                            # :6358
        s.sort(key=lambda x: x.upper().lower())                   # :6359, CASE_INSENSITIVE_ORDER
        for i in range(length):                                   # :6360-6361
            a[i].set_string(s[i])
    else:                                                         # :6362
        func.interp.error("Mixed strings and numbers")            # :6363
        return a                                                  # :6364
    while func.interp.next_token() == ord(','):                   # :6366
        func.interp.get_comma()                                   # :6367
        b = func.get_array()                                      # :6368
        if len(b) != length:                                      # :6369
            func.interp.error("Arrays must have same length")     # :6370
            return a                                              # :6371
        c = [b[indexes[jj]] for jj in range(length)]              # :6373-6376
        for jj in range(length):                                  # :6377-6379
            b[jj] = c[jj]
    func.interp.get_right_paren()                                 # :6381
    return a                                                      # :6382


def _get_rank_positions(func) -> list[Variable]:
    """`Functions.getRankPositions()`, `Functions.java:6385-6415`."""
    func.interp.get_left_paren()                                  # :6386
    a = func.get_array()                                          # :6387
    func.interp.get_right_paren()                                 # :6388
    length = len(a)                                               # :6389
    n_numbers = sum(1 for v in a if v.get_string() is None)       # :6390-6394
    if n_numbers != length and n_numbers != 0:                    # :6395
        func.interp.error("Mixed strings and numbers")            # :6396
        return a                                                  # :6397
    if n_numbers == length:                                       # :6401
        indexes = _rank_doubles([v.get_value() for v in a])       # :6402-6405
    else:
        indexes = _rank_strings([v.get_string() for v in a])      # :6407-6410
    return [Variable(0, float(idx), None) for idx in indexes]     # :6412-6414


def _get_array_statistics(func) -> list[Variable]:
    """`Functions.getArrayStatistics()`, `Functions.java:6417-6455`."""
    func.interp.get_left_paren()                                  # :6418
    a = func.get_array()                                          # :6419
    minv = func.get_next_variable()                               # :6420
    maxv = mean = std = None                                      # :6421
    func.interp.get_token()                                       # :6422
    arg = 1                                                       # :6423
    while func.interp.token == ord(','):                          # :6424
        arg += 1                                                  # :6425
        if arg == 2:                                              # :6427
            maxv = func.get_variable()
        elif arg == 3:                                            # :6428
            mean = func.get_variable()
        elif arg == 4:                                            # :6429
            std = func.get_variable()
        else:                                                     # :6430
            func.interp.error("')' expected")
        func.interp.get_token()                                   # :6432
    if func.interp.token != ord(')'):                             # :6434
        func.interp.error("')' expected")
    n = len(a)                                                    # :6435
    total = 0.0                                                   # :6436
    sum2 = 0.0                                                    # :6436
    min_val = math.inf                                            # :6437
    max_val = -math.inf                                           # :6438
    for elem in a:                                                # :6439-6445
        val = elem.get_value()                                    # :6440
        total += val                                              # :6441
        sum2 += val * val                                         # :6442
        if val < min_val:                                         # :6443
            min_val = val
        if val > max_val:                                         # :6444
            max_val = val
    minv.set_value(min_val)                                       # :6446
    if maxv is not None:                                          # :6447
        maxv.set_value(max_val)
    if mean is not None:                                          # :6448
        mean.set_value(java_math.divide(total, float(n)))
    if std is not None:                                           # :6449-6453
        std_dev = java_math.divide(n * sum2 - total * total, float(n))
        var_sample = java_math.divide(std_dev, float(n - 1))
        std.set_value(float("nan") if (math.isnan(var_sample) or var_sample < 0.0)
                      else math.sqrt(var_sample))
    return a                                                      # :6454


def _get_sequence(func) -> list[Variable]:
    """`Functions.getSequence()`, `Functions.java:6457-6463`."""
    n = _jint(func.get_arg())                                     # :6458
    if n < 0:
        func.interp.error("Negative array size")
        n = 0
    return [Variable(0, float(i), None) for i in range(n)]        # :6459-6462


def _fill_array(func) -> list[Variable]:
    """`Functions.fillArray()`, `Functions.java:6465-6472`."""
    func.interp.get_left_paren()                                  # :6466
    a = func.get_array()                                          # :6467
    v = func.get_last_arg()                                       # :6468
    for elem in a:                                                # :6469-6470
        elem.set_value(v)
    return a                                                      # :6471


def _resample_array(func) -> list[Variable]:
    """`Functions.resampleArray()` + `Tools.resampleArray()`, `:6474-6489`, `Tools.java:322-350`."""
    func.interp.get_left_paren()                                  # :6475
    a1 = func.get_array()                                         # :6476
    len1 = len(a1)                                                # :6477
    len2 = _jint(func.get_last_arg())                             # :6478
    if len1 == 0 or len2 <= 0:                                    # :6479
        func.interp.error("Cannot resample from or to zero-length")  # :6480
    y1 = [v.get_value() for v in a1]                              # :6481-6483
    # `Tools.resampleArray(double[], int)`, `Tools.java:322-350`
    if len1 == 1:                                                 # :329-333
        y2 = [y1[0]] * len2
    else:
        factor = java_math.divide(float(len2 - 1), float(len1 - 1))  # :324
        y2 = [0.0] * len2                                         # :325
        for jj in range(len2 - 1):                                # :340-347
            pos = jj / factor                                     # :339, :341
            left_pos = int(math.floor(pos))                       # :342
            right_pos = left_pos + 1                              # :343
            fraction = pos - math.floor(pos)                      # :344
            y2[jj] = y1[left_pos] + fraction * (y1[right_pos] - y1[left_pos])  # :345-346
        y2[len2 - 1] = y1[len1 - 1]                               # :348
    return [Variable(0, val, None) for val in y2]                 # :6485-6488


def _reverse_array(func) -> list[Variable]:
    """`Functions.reverseArray()`, `Functions.java:6491-6502`."""
    func.interp.get_left_paren()                                  # :6492
    a = func.get_array()                                          # :6493
    func.interp.get_right_paren()                                 # :6494
    n = len(a)                                                    # :6495
    for i in range(n // 2):                                       # :6496-6500
        a[i], a[n - i - 1] = a[n - i - 1], a[i]
    return a                                                      # :6501


def _rotate_array(func) -> list[Variable]:
    """`Functions.rotateArray()`, `Functions.java:6504-6521`."""
    func.interp.get_left_paren()                                  # :6505
    a = func.get_array()                                          # :6506
    func.interp.get_comma()                                       # :6507
    rot = _jint(func.interp.get_expression())                     # :6508
    func.interp.get_right_paren()                                 # :6509
    length = len(a)                                               # :6510
    if length == 0:
        return a
    while rot < 0:                                                # :6511-6512
        rot += length
    b = [None] * length                                           # :6513
    for i in range(length):                                       # :6514-6517
        b[(i + rot) % length] = a[i]
    for i in range(length):                                       # :6518-6519
        a[i] = b[i]
    return a                                                      # :6520


def _find_1d_maxima(xx: list[float], tolerance: float, edge_mode: int) -> list[int]:
    """`MaximumFinder.findMaxima(double[], double, int)`, `MaximumFinder.java:304-399`."""
    INCLUDE_EDGE = 0                                              # :305
    CIRCULAR = 2                                                  # :306
    length = len(xx)                                              # :307
    orig_len = length                                             # :308
    if length < 2:                                                # :309-310
        return []
    if tolerance < 0:                                             # :311-312
        tolerance = 0.0
    if edge_mode == CIRCULAR:                                     # :313-322
        xx = list(xx) * 3
        length *= 3
    max_positions: list[int] = []                                 # :323
    j_start = 0                                                   # :324
    min_val = math.nan                                            # :325
    max_val = math.nan                                            # :325
    while True:                                                   # :326-332
        max_val = xx[j_start]
        min_val = xx[j_start]
        j_start += 1
        if not math.isnan(min_val):
            break
        if j_start >= len(xx):
            return []
    max_pos = j_start - 1                                         # :333
    last_max_pos = -1                                             # :334
    left_valley_found = edge_mode == INCLUDE_EDGE                 # :335
    for jj in range(j_start, length):                             # :337-359
        val = xx[jj]                                              # :338
        if val > min_val + tolerance:                             # :339-340
            left_valley_found = True
        if val > max_val and left_valley_found:                   # :341-344
            max_val = val
            max_pos = jj
        if left_valley_found:                                     # :345-346
            last_max_pos = max_pos
        if val < max_val - tolerance and left_valley_found:       # :347-353
            max_positions.append(max_pos)
            left_valley_found = False
            min_val = val
            max_val = val
        if val < min_val:                                         # :354-358
            min_val = val
            if not left_valley_found:
                max_val = val
    if edge_mode == INCLUDE_EDGE:                                 # :360-365
        if len(max_positions) > 0 and max_positions[-1] != last_max_pos:
            max_positions.append(last_max_pos)
        if len(max_positions) == 0 and max_val - min_val >= tolerance:
            max_positions.append(last_max_pos)
    max_count = len(max_positions)                                # :366-368
    max_values = [0.0] * max_count                                # :369
    for jj in range(max_count):                                   # :370-379
        pos = max_positions[jj]
        mid_pos = float(pos)
        while pos < length - 1 and xx[pos] == xx[pos + 1]:
            mid_pos += 0.5
            pos += 1
        max_positions[jj] = int(mid_pos)
        max_values[jj] = xx[max_positions[jj]]
    rank_positions = _rank_doubles(max_values)                    # :380
    return_arr = [0] * max_count                                  # :381
    for jj in range(max_count):                                   # :382-385
        return_arr[max_count - jj - 1] = max_positions[rank_positions[jj]]
    if edge_mode == CIRCULAR:                                     # :386-397
        return_arr = [p - orig_len for p in return_arr if 0 <= p - orig_len < orig_len]
    return return_arr                                             # :398


def _find_array_maxima(func, minima: bool) -> list[Variable]:
    """`Functions.findArrayMaxima(boolean)`, `Functions.java:6523-6547`."""
    edge_mode = 0                                                 # :6524
    func.interp.get_left_paren()                                  # :6525
    a = func.get_array()                                          # :6526
    tolerance = func.get_next_arg()                               # :6527
    if func.interp.next_token() == ord(','):                      # :6528
        func.interp.get_comma()                                   # :6529
        edge_mode = _jint(func.interp.get_expression())           # :6530
    func.interp.get_right_paren()                                 # :6532
    d = [v.get_value() for v in a]                                # :6533-6536
    if minima:                                                    # :6538-6541
        # `MaximumFinder.findMinima(double[], double, int)`, `MaximumFinder.java:414-421`
        maxima = _find_1d_maxima([-x for x in d], tolerance, edge_mode)
    else:
        maxima = _find_1d_maxima(d, tolerance, edge_mode)
    return [Variable(0, float(idx), None) for idx in maxima]      # :6542-6546


def _get_vertex_angles(func) -> list[Variable]:
    """`Functions.getVertexAngles()`, `Functions.java:6549-6581`."""
    func.interp.get_left_paren()                                  # :6550
    xx = func.get_array()                                         # :6551
    func.interp.get_comma()                                       # :6552
    yy = func.get_array()                                         # :6553
    func.interp.get_comma()                                       # :6554
    arm = _jint(func.interp.get_expression())                     # :6555
    length = len(xx)                                              # :6556
    if len(yy) != length:                                         # :6557
        func.interp.error("Same size expected")                   # :6558
    func.interp.get_right_paren()                                 # :6562
    x = [v.get_value() for v in xx]                               # :6564-6567
    y = [v.get_value() for v in yy]
    out: list[Variable] = []
    for mid in range(length):                                     # :6568-6577
        left = (mid + 10 * length - arm) % length                 # :6569
        right = (mid + arm) % length                              # :6570
        dotprod = (x[right] - x[mid]) * (x[left] - x[mid]) + (y[right] - y[mid]) * (y[left] - y[mid])  # :6571
        crossprod = (x[right] - x[mid]) * (y[left] - y[mid]) - (y[right] - y[mid]) * (x[left] - x[mid])  # :6572
        phi = 180.0 - 180.0 / math.pi * math.atan2(crossprod, dotprod)  # :6573
        while phi >= 180.0:                                       # :6574-6575
            phi -= 360.0
        out.append(Variable(0, phi, None))                        # :6578-6579
    return out                                                    # :6580


def _show_array(func) -> None:
    """`Functions.showArray()`, `Functions.java:6583-6644`."""
    from pyfiji.ij1.results_table import ResultsTable

    max_length = 0                                                # :6584
    title = "Arrays"                                              # :6585
    arrays: list[list[Variable]] = []                             # :6586
    names: list[str] = []                                         # :6587
    func.interp.get_left_paren()                                  # :6588
    while True:                                                   # :6589-6601
        if func.is_string_arg() and not func.is_array_arg():      # :6590
            title = func.get_string()                             # :6591
        else:
            sym_addr = func.pgm.code[func.interp.pc + 1] >> mc.TOK_SHIFT  # :6593
            names.append(func.pgm.table[sym_addr].str)            # :6594
            a = func.get_array()                                  # :6595
            arrays.append(a)                                      # :6596
            if len(a) > max_length:                               # :6597-6598
                max_length = len(a)
        func.interp.get_token()                                   # :6600
        if func.interp.token != ord(','):                         # :6601
            break
    if func.interp.token != ord(')'):                             # :6602
        func.interp.error("')' expected")                         # :6603
    n = len(arrays)                                               # :6604
    if n == 1:                                                    # :6605-6609
        if title == "Arrays":
            title = names[0]
        names[0] = "Value"
    rt = ResultsTable()                                           # :6610
    open_paren_idx = title.find("(")                              # :6612
    show_row_numbers = False                                      # :6613
    if open_paren_idx >= 0:                                       # :6614-6623
        options = title[open_paren_idx:]
        title = title[:open_paren_idx].strip()
        show_row_numbers = ("row" in options) or ("1" in options)
        if not show_row_numbers and "index" in options:
            for i in range(max_length):
                rt.set_value("Index", i, str(i))
    if show_row_numbers:                                          # :6624-6625
        rt.show_row_numbers(True)
    for arr_idx, a in enumerate(arrays):                          # :6626-6640
        heading = names[arr_idx]
        for i in range(max_length):
            if i >= len(a):
                rt.set_value(heading, i, "")
                continue
            s = a[i].get_string()
            if s is not None:
                rt.set_value(heading, i, s)
            else:
                rt.set_value(heading, i, a[i].get_value())
    _show_table(func, rt, title)                                  # :6641-6642
    return None                                                   # :6643


# ---------------------------------------------------------------------------
# Headless-safe Named Table Registry & Results helpers
# ---------------------------------------------------------------------------

#: Headless fallback map for named `Table` windows (`title != "Results"`) when
#: `text_window.show_listener` is `None`. When a `show_listener` IS installed,
#: `rt.show(title)` registers the real `TextWindow` on `WindowManager` and
#: `_get_rt` reads from it directly.
_NAMED_TABLES: dict[str, object] = {}


def clear_named_tables() -> None:
    """Clear the headless named-table registry (for test isolation)."""
    _NAMED_TABLES.clear()


def _show_table(func, rt, title: str | None) -> None:
    """Display `rt` under `title`, falling back to `_NAMED_TABLES` if headless."""
    from pyfiji.ij1 import analyzer, text_window

    if title is None:
        title = "Results"
    if title == "Results":
        if rt is not analyzer.get_results_table():
            analyzer.set_results_table(rt)
        rt.show("Results")
        func.currentTable = rt
        return
    rt.title = title
    _NAMED_TABLES[title] = rt
    func.currentTable = rt
    if text_window.show_listener is not None:
        rt.show(title)


def _get_results_table_for_read(func, report_errors: bool):
    """`Functions.getResultsTable(boolean reportErrors)`, `Functions.java:1300-1324`."""
    from pyfiji.ij1 import analyzer, text_window
    from pyfiji.ij1.window_manager import WindowManager

    rt = analyzer.get_results_table()                             # :1301
    size = rt.size()                                              # :1302
    if size == 0:                                                 # :1303-1312
        frame = WindowManager.front_window                        # :1304
        if frame is None:                                         # :1305-1306
            frame = WindowManager.get_frame("Results")
        if frame is not None and text_window.is_text_window(frame):  # :1307
            tp = frame.get_text_panel()
            cand = tp.get_results_table() if hasattr(tp, "get_results_table") else tp.rt
            if cand is not None:
                rt = cand
                size = rt.size()
    if size == 0 and report_errors:                               # :1321-1322
        func.interp.error("No results found")
    return rt                                                     # :1323


def _get_rt(func, title: str | None):
    """`Functions.getRT(String title)`, `Functions.java:7637-7688`."""
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.window_manager import WindowManager

    if getattr(func.interp, "applyMacroTable", None) is not None and title is None:  # :7638-7639
        return func.interp.applyMacroTable
    rt = None                                                     # :7640
    frame = None                                                  # :7641
    if title is None:                                             # :7642-7657
        front = WindowManager.front_window                        # :7643
        if front is not None and text_window.is_text_window(front):  # :7644-7646
            frame = front
            tp = frame.get_text_panel()
            rt = tp.get_results_table() if hasattr(tp, "get_results_table") else tp.rt
            if rt is None:                                        # :7648-7651
                if func.currentTable is not None:
                    return func.currentTable
                frame = None
            else:                                                 # :7652-7655
                func.currentTable = rt
                return rt
    if title is None and rt is None and func.currentTable is not None:  # :7658-7659
        return func.currentTable
    if title is None:                                             # :7660-7661
        title = "Results"
    if frame is None:                                             # :7662-7666
        cand = WindowManager.get_frame(title)
        if cand is not None and text_window.is_text_window(cand):
            frame = cand
    if frame is None:                                             # :7667-7682
        if title in _NAMED_TABLES:
            rt = _NAMED_TABLES[title]
            func.currentTable = rt
            return rt
        if title != "Results":                                    # :7668-7669
            return None
        for win in WindowManager.get_all_non_image_windows():     # :7670-7678
            if win is not None and text_window.is_text_window(win):
                wtitle = win.get_title() if hasattr(win, "get_title") else getattr(win, "title", None)
                if wtitle not in ("Results", "Log"):
                    tp = win.get_text_panel()
                    rt = tp.get_results_table() if hasattr(tp, "get_results_table") else tp.rt
                    if rt is not None:
                        break
        if rt is not None:                                        # :7679-7680
            func.currentTable = rt
        return rt                                                 # :7681
    tp = frame.get_text_panel()                                   # :7685
    rt = tp.get_results_table() if hasattr(tp, "get_results_table") else tp.rt
    func.currentTable = rt                                        # :7686
    return rt                                                     # :7687


def get_results_table(func, title: str | None):
    """`Functions.getResultsTable(String title)`, `Functions.java:7626-7635`."""
    from pyfiji.ij1 import analyzer

    rt = _get_rt(func, title)                                     # :7627
    if title is None:                                             # :7628
        title = "Results"
    if rt is None and title == "Results":                         # :7629-7630
        rt = analyzer.get_results_table()
    if rt is None:                                                # :7631-7632
        func.interp.error(f'"{title}" table not found')
    return rt                                                     # :7634


# ---------------------------------------------------------------------------
# Results functions, `Functions.java:1220-1372`, `:1461-1464`
# ---------------------------------------------------------------------------

def get_results_count(func) -> float:
    """`Functions.getResultsCount()`, `Functions.java:1461-1464` (`nResults` / `getResultsCount`)."""
    from pyfiji.ij1 import analyzer

    func.interp.get_parens()                                      # :1462
    return float(analyzer.get_results_table().get_counter())      # :1463


def get_result(func, rt=None) -> float:
    """`Functions.getResult(ResultsTable)`, `Functions.java:1220-1252`."""
    from pyfiji.ij1.results_table import parse_double

    func.interp.get_left_paren()                                  # :1221
    column = func.get_string()                                    # :1222
    row = -1                                                      # :1223
    if func.interp.next_token() == ord(','):                      # :1224-1227
        func.interp.get_comma()
        row = _jint(func.interp.get_expression())
    if func.interp.next_token() == ord(','):                      # :1228-1232
        func.interp.get_comma()
        title = func.get_string()
        rt = get_results_table(func, title)
    if rt is None:                                                # :1233-1234
        rt = _get_results_table_for_read(func, True)
    func.interp.get_right_paren()                                 # :1235
    counter = rt.size()                                           # :1236
    if row == -1:                                                 # :1237
        row = counter - 1
    if row < 0 or row >= counter:                                 # :1238-1239
        func.interp.error(f"Row ({row}) out of range")
    col = rt.get_column_index(column)                             # :1240
    if not rt.column_exists(col):                                 # :1241-1242
        return float("nan")
    value = rt.get_value_as_double(col, row)                      # :1244
    if math.isnan(value):                                         # :1245-1249
        s = rt.get_string_value(col, row)
        if s is not None and s != "NaN":
            value = parse_double(s)
    return value                                                  # :1250


def get_result_string(func, rt=None) -> str:
    """`Functions.getResultString(ResultsTable)`, `Functions.java:1254-1283`."""
    func.interp.get_left_paren()                                  # :1255
    column = func.get_string()                                    # :1256
    row = -1                                                      # :1257
    if func.interp.next_token() == ord(','):                      # :1258-1261
        func.interp.get_comma()
        row = _jint(func.interp.get_expression())
    if func.interp.next_token() == ord(','):                      # :1262-1266
        func.interp.get_comma()
        title = func.get_string()
        rt = get_results_table(func, title)
    func.interp.get_right_paren()                                 # :1267
    if rt is None:                                                # :1268-1269
        rt = _get_results_table_for_read(func, True)
    counter = rt.size()                                           # :1270
    if row == -1:                                                 # :1271
        row = counter - 1
    if row < 0 or row >= counter:                                 # :1272-1273
        func.interp.error(f"Row ({row}) out of range")
    col = rt.get_column_index(column)                             # :1274
    if rt.column_exists(col):                                     # :1275-1276
        return rt.get_string_value(col, row)
    label = rt.get_label(row) if column == "Label" else None      # :1278-1280
    return label if label is not None else "null"                 # :1281


def get_result_label(func) -> str:
    """`Functions.getResultLabel()`, `Functions.java:1285-1298`."""
    from pyfiji.ij1.results_table import COLUMN_NOT_FOUND

    row = _jint(func.get_arg())                                   # :1286
    rt = _get_results_table_for_read(func, True)                  # :1287
    counter = rt.size()                                           # :1288
    if row < 0 or row >= counter:                                 # :1289-1290
        func.interp.error(f"Row ({row}) out of range")
    label = rt.get_label(row)                                     # :1291
    if label is not None:                                         # :1292-1293
        return label
    if rt.get_column_index("Label") != COLUMN_NOT_FOUND:          # :1295-1296
        label = rt.get_string_value("Label", row)
        return label if label is not None else ""
    return ""


def set_result(func, rt=None) -> None:
    """`Functions.setResult(ResultsTable)`, `Functions.java:1326-1365`."""
    from pyfiji.ij1 import analyzer

    func.interp.get_left_paren()                                  # :1327
    column = func.get_string()                                    # :1328
    func.interp.get_comma()                                       # :1329
    row = _jint(func.interp.get_expression())                     # :1330
    func.interp.get_comma()                                       # :1331
    value = 0.0                                                   # :1332
    string_value = None                                           # :1333
    is_label = (column == "Label")                                # :1334
    if func.is_string_arg() or is_label:                          # :1335
        string_value = func.get_string()                          # :1336
    else:
        value = func.interp.get_expression()                      # :1338
    if func.interp.next_token() == ord(','):                      # :1339-1343
        func.interp.get_comma()
        title = func.get_string()
        rt = get_results_table(func, title)
    func.interp.get_right_paren()                                 # :1344
    if rt is None:                                                # :1345-1349
        rt = analyzer.get_results_table()
        func.resultsPending = True
    else:
        func.unUpdatedTable = rt
    if row < 0 or row > rt.size():                                # :1350-1351
        func.interp.error(f"Row ({row}) out of range")
    if row == rt.size():                                          # :1352-1353
        rt.increment_counter()
    try:                                                          # :1354-1364
        if string_value is not None:
            if is_label:
                rt.set_label(string_value, row)
            else:
                rt.set_value(column, row, string_value)
        else:
            rt.set_value(column, row, value)
    except Exception as e:
        func.interp.error(str(e))


def update_results(func) -> None:
    """`Functions.updateResults()`, `Functions.java:1367-1372`."""
    from pyfiji.ij1 import analyzer

    func.interp.get_parens()                                      # :1368
    rt = analyzer.get_results_table()                             # :1369
    rt.show("Results")                                            # :1370
    func.resultsPending = False                                   # :1371


# ---------------------------------------------------------------------------
# `Table.*`, `Functions.java:7222-7635`
# ---------------------------------------------------------------------------

def do_table(func) -> Variable | None:
    """`Functions.doTable()`, `Functions.java:7222-7298`."""

    func.interp.get_token()                                       # :7223
    if func.interp.token != ord('.'):
        func.interp.error("'.' expected")
    func.interp.get_token()                                       # :7226
    if func.interp.token not in (
        mc.WORD, mc.NUMERIC_FUNCTION, mc.PREDEFINED_FUNCTION, mc.STRING_FUNCTION
    ):                                                            # :7227-7228
        func.interp.error("Function name expected: ")
    name = func.interp.tokenString                                # :7229
    if name in ("create", "reset"):                               # :7230-7231, :7246-7247
        return _reset_table(func)
    if name == "size":                                            # :7232-7233
        return Variable(0, float(get_results_table(func, func.get_title_arg()).size()), None)
    if name == "get":                                             # :7234-7235
        return Variable(0, get_result(func, _get_rt(func, None)), None)
    if name == "getColumn":                                       # :7236-7237
        return _get_column(func)
    if name == "columnExists":                                    # :7238-7239
        return _column_exists(func)
    if name == "getString":                                       # :7240-7241
        return Variable(0, 0.0, get_result_string(func, _get_rt(func, None)))
    if name == "set":                                             # :7242-7243
        return _set_table_value(func)
    if name == "setColumn":                                       # :7244-7245
        return _set_table_column(func)
    if name == "update":                                          # :7248-7249
        return _update_table(func)
    if name == "applyMacro":                                      # :7250-7251
        return _apply_macro_to_table(func)
    if name == "deleteRows":                                      # :7252-7253
        return _delete_rows(func)
    if name == "deleteColumn":                                    # :7254-7255
        return _delete_column(func)
    if name == "renameColumn":                                    # :7256-7257
        return _rename_column(func)
    if name == "save":                                            # :7258-7259
        return _save_table(func)
    if name == "open":                                            # :7260-7261
        return _open_table(func)
    if name == "title":                                           # :7262-7263
        return Variable(0, 0.0, get_results_table(func, func.get_title_arg()).get_title())
    if name == "headings":                                        # :7264-7265
        return Variable(
            0, 0.0, get_results_table(func, func.get_title_arg()).get_column_headings()
        )
    if name == "allHeadings":                                     # :7266-7267
        return _get_all_headings(func)
    if name == "showRowNumbers":                                  # :7268-7269
        return _show_row_numbers(func, True)
    if name == "showRowIndexes":                                  # :7270-7271
        return _show_row_numbers(func, False)
    if name.startswith("saveColumnHeader"):                       # :7272-7273
        return _save_column_headers(func)
    if name == "sort":                                            # :7274-7275
        return _sort_table(func)
    if name == "hideRowNumbers":                                  # :7276-7278
        get_results_table(func, func.get_title_arg()).show_row_numbers(False)
        return None
    if name == "rename":                                          # :7279-7281
        _rename_results(func)
        return None
    if name.startswith("showArray"):                              # :7282-7284
        return _show_array(func)
    if name == "getSelectionStart":                               # :7285-7286
        return _get_selection_start(func)
    if name == "getSelectionEnd":                                 # :7287-7288
        return _get_selection_end(func)
    if name == "setSelection":                                    # :7289-7290
        return _set_selection(func)
    if name in ("setLocAndSize", "setLocationAndSize"):           # :7291-7292
        return _set_table_loc_and_size(func)
    if name in ("showHistogramTable", "list"):                    # :7293-7294
        return _table_list(func)
    func.interp.error("Unrecognized function name")               # :7296
    return None


def _reset_table(func) -> None:
    """`Functions.resetTable()`, `Functions.java:7411-7434` (`Table.create` / `Table.reset`)."""
    from pyfiji.ij1 import analyzer
    from pyfiji.ij1.results_table import ResultsTable

    title = func.get_title_arg()                                  # :7412
    if title == "Results":                                        # :7414-7421
        rt = analyzer.get_results_table()
        rt.show_row_numbers(False)
        rt.reset()
        rt.show("Results")
        func.currentTable = rt
        return None
    existing = _get_rt(func, title)                               # :7422
    if existing is None:                                          # :7422-7425
        rt = ResultsTable()
        _show_table(func, rt, title)
    else:                                                         # :7426-7432
        rt = get_results_table(func, title)
        rt.reset()
        func.currentTable = rt
        if rt is analyzer.get_results_table():
            func.resultsPending = True
    return None                                                   # :7433


def _set_table_value(func) -> None:
    """`Functions.setTableValue()`, `Functions.java:7382-7386`."""
    rt = _get_rt(func, None)                                      # :7383
    set_result(func, rt)                                          # :7384
    return None


def _set_table_column(func) -> None:
    """`Functions.setTableColumn()` + `ResultsTable.setColumn()`, `:7388-7399`, `ResultsTable.java:777-805`."""
    from pyfiji.ij1.results_table import COLUMN_NOT_FOUND

    column = func.get_first_string()                              # :7389
    array: list[Variable] = []                                    # :7390
    if func.interp.next_token() != ord(')'):                      # :7391-7394
        func.interp.get_comma()
        array = func.get_array()
    rt = get_results_table(func, func.get_title())                # :7395
    # `ResultsTable.setColumn(String, Variable[])`, `ResultsTable.java:777-805`
    if column is not None:                                        # :778
        initial_size = rt.size()                                  # :780
        col = rt.get_column_index(column)                         # :781
        if col == COLUMN_NOT_FOUND:                               # :782-783
            col = rt.get_free_column(column)
        for i, elem in enumerate(array):                          # :784-789
            s = elem.get_string()
            if s is not None:
                rt.set_value(col, i, s)
            else:
                rt.set_value(col, i, elem.get_value())
        if len(array) < rt.size():                                # :790-793
            for i in range(len(array), rt.size()):
                rt.set_value(col, i, "")
        if initial_size > 0 and rt.size() > initial_size:         # :794-804
            for c in range(rt._last_column + 1):
                if c != col and rt._columns[c] is not None and rt._headings[c] is not None:
                    for i in range(initial_size, rt.size()):
                        rt.set_value(c, i, "")
    _show_table(func, rt, rt.get_title())                         # :7397
    return None


def _get_column(func) -> Variable | None:
    """`Functions.getColumn()` + `ResultsTable.getColumnAsVariables()`, `:7500-7510`, `ResultsTable.java:736-774`."""
    from pyfiji.ij1.results_table import COLUMN_NOT_FOUND

    col_name = func.get_first_string()                            # :7501
    rt = get_results_table(func, func.get_title())                # :7502
    try:
        # `ResultsTable.getColumnAsVariables(String)`, `ResultsTable.java:736-774`
        if col_name == "Label" and rt._row_labels is not None:    # :737-745
            n = rt.size()
            labels = [Variable(0, 0.0, rt.get_label(i) or "") for i in range(n)]
            return Variable(0, 0.0, None, labels)
        col = rt.get_column_index(col_name)                       # :746
        if col == COLUMN_NOT_FOUND or rt._columns[col] is None:   # :747-748
            raise ValueError(f'"{col_name}" column not found')
        n_values = rt.size()                                      # :750
        values: list[Variable] = []
        str_col = rt._string_columns.get(col) if rt._string_columns is not None else None
        for row in range(n_values):                               # :752-766
            val = rt._columns[col][row]
            s = None
            if math.isnan(val) and str_col is not None and 0 <= row < len(str_col):
                s = str_col[row]
            if s is not None:
                values.append(Variable(0, 0.0, s))
            else:
                values.append(Variable(0, val, None))
        return Variable(0, 0.0, None, values)                     # :7505
    except Exception as e:                                        # :7506-7508
        func.interp.error(str(e))
    return None


def _column_exists(func) -> Variable:
    """`Functions.columnExists()`, `Functions.java:7512-7516`."""
    col = func.get_first_string()                                 # :7513
    rt = get_results_table(func, func.get_title())                # :7514
    return Variable(0, 1.0 if rt.column_exists(col) else 0.0, None)  # :7515


def _update_table(func) -> None:
    """`Functions.updateTable()`, `Functions.java:7401-7409`."""
    from pyfiji.ij1 import analyzer

    title = func.get_title_arg()                                  # :7402
    rt = get_results_table(func, title)                           # :7403
    _show_table(func, rt, rt.get_title())                         # :7404
    func.unUpdatedTable = None                                    # :7405
    if rt is analyzer.get_results_table():                        # :7406-7407
        func.resultsPending = False
    return None


def _delete_rows(func) -> None:
    """`Functions.deleteRows()` + `ResultsTable.deleteRows()`, `:7473-7485`, `ResultsTable.java:991-996`."""
    row1 = _jint(func.get_first_arg())                            # :7474
    row2 = _jint(func.get_next_arg())                             # :7475
    title = func.get_title()                                      # :7476
    rt = get_results_table(func, title)                           # :7477
    if row1 < 0:                                                  # ResultsTable.java:992
        row1 = 0
    n = row2 - row1 + 1                                           # :993
    for _ in range(n):                                            # :994-995
        rt.delete_row(row1)
    _show_table(func, rt, rt.get_title())                         # :7483
    return None


def _delete_column(func) -> None:
    """`Functions.deleteColumn()` + `ResultsTable.deleteColumn()`, `:7487-7498`, `ResultsTable.java:999-1006`."""
    from pyfiji.ij1.results_table import COLUMN_NOT_FOUND

    column = func.get_first_string()                              # :7488
    title = func.get_title()                                      # :7489
    rt = get_results_table(func, title)                           # :7490
    try:                                                          # :7491-7496
        col = rt.get_column_index(column)                         # ResultsTable.java:1000
        if col == COLUMN_NOT_FOUND:                               # :1001-1002
            raise ValueError(f'"{column}" column not found')
        rt._columns[col] = None                                   # :1003
        rt._headings[col] = "-"                                   # :1004
        rt._column_deleted = True                                 # :1005
        func.unUpdatedTable = rt                                  # :7493
    except Exception as e:
        func.interp.error(str(e))
    return None


def _rename_column(func) -> None:
    """`Functions.renameColumn()` + `ResultsTable.renameColumn()`, `:7518-7530`, `ResultsTable.java:1009-1017`."""
    from pyfiji.ij1.results_table import COLUMN_NOT_FOUND

    old_name = func.get_first_string()                            # :7519
    new_name = func.get_next_string()                             # :7520
    title = func.get_title()                                      # :7521
    rt = get_results_table(func, title)                           # :7522
    try:                                                          # :7523-7528
        old_col = rt.get_column_index(old_name)                   # ResultsTable.java:1010
        if old_col == COLUMN_NOT_FOUND:                           # :1011-1012
            raise ValueError(f'"{old_name}" column not found')
        new_col = rt.get_column_index(new_name)                   # :1013
        if rt.column_exists(new_col):                             # :1014-1015
            raise ValueError(f'"{new_name}" column exists')
        rt._headings[old_col] = new_name                          # :1016
        func.unUpdatedTable = rt                                  # :7525
    except Exception as e:
        func.interp.error(str(e))
    return None


def _show_row_numbers(func, numbers: bool) -> None:
    """`Functions.showRowNumbers(boolean)`, `Functions.java:7532-7541`."""
    show = _jint(func.get_first_arg()) != 0                       # :7533
    rt = get_results_table(func, func.get_title())                # :7534
    if numbers:                                                   # :7535-7538
        rt.show_row_numbers(show)
    else:
        rt.show_row_indexes(show)
    func.unUpdatedTable = rt                                      # :7539
    return None


def _save_column_headers(func) -> None:
    """`Functions.saveColumnHeaders()`, `Functions.java:7543-7549`."""
    save = _jint(func.get_first_arg()) != 0                       # :7544
    rt = get_results_table(func, func.get_title())                # :7545
    rt.save_column_headings(save)                                 # :7546
    func.unUpdatedTable = rt                                      # :7547
    return None                                                   # :7548


def _headings_as_variable_names(names: list[str]) -> list[str]:
    """`ResultsTable.getHeadingsAsVariableNames(String[])`, `ResultsTable.java:1553-1574`."""
    out = list(names)                                             # :1554
    for i in range(len(out)):                                     # :1555-1572
        if out[i] and "0" <= out[i][0] <= "9":                    # :1556-1557
            out[i] = "_" + out[i]
        out[i] = re.sub(r"[^A-Za-z0-9_]", "_", out[i])            # :1558
        postfix = 0
        while True:                                               # :1559-1571
            is_duplicate = any(out[i] == out[j] for j in range(i))  # :1560-1566
            if not is_duplicate:                                  # :1567
                break
            if postfix > 0:                                       # :1568-1569
                out[i] = out[i][:out[i].rfind("_")]
            out[i] += f"_{postfix}"                               # :1570
            postfix += 1
    return out                                                    # :1573


def _get_variable_as_string(interp, name: str) -> str | None:
    """`Interpreter.getVariableAsString(String)`, `Interpreter.java:2411-2418`."""
    s = interp.get_string_variable(name)                          # :2412
    if s is None:                                                 # :2413-2416
        value = interp.get_variable2(name)                        # :2414
        if not math.isnan(value):                                 # :2415
            s = java_math.double_string(value)
    return s                                                      # :2417


def _set_interp_variable_str(interp, name: str, value: str | None) -> None:
    """`Interpreter.setVariable(String, String)`, `Interpreter.java:2370-2379` (allows `None`)."""
    for i in range(interp.topOfStack + 1):
        index = interp.stack[i].symTabIndex
        if interp.pgm.table[index].str == name:
            interp.stack[i].set_string(value)
            break


def _apply_macro_on_rt(rt, macro_code: str) -> bool:
    """`ResultsTable.applyMacro(String)`, `ResultsTable.java:1453-1536`."""
    from pyfiji.ij1 import macro as macro_module
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.window_manager import WindowManager

    column_headings = rt.get_headings()                           # :1454
    column_names = _headings_as_variable_names(column_headings)   # :1455
    column_indices = [rt.get_column_index(h) for h in column_headings]  # :1456-1458

    parts = ["var "]                                              # :1461-1476
    n_rows = rt.size()
    for i, col_name in enumerate(column_names):                   # :1463-1471
        parts.append(col_name)
        parts.append("=")
        if column_indices[i] < 0:
            lbl0 = (
                rt._row_labels[0]
                if (n_rows > 0 and rt._row_labels is not None and len(rt._row_labels) > 0)
                else None
            )
            parts.append('""' if lbl0 is None else '"' + lbl0.replace('"', "") + '"')
        else:
            val0 = abs(rt.get_value_as_double(column_indices[i], 0)) if n_rows > 0 else 0.0
            parts.append(java_math.double_string(val0))
        parts.append(",")
    parts.append("row;\nfunction dummy() {}\n")                  # :1472-1473
    parts.append(macro_code)                                      # :1474
    parts.append(";\n")                                           # :1475
    code = "".join(parts)                                         # :1476
    pc_start = 9 + 4 * len(column_names)                          # :1477

    interp = Interpreter()                                        # :1478
    interp.applyMacroTable = rt                                   # :1479

    saved_state = (
        Interpreter.instance,
        macro_module.batch_mode,
        Interpreter.imageTable,
        Interpreter.imageActivations,
        WindowManager.temp_current_image,
    )
    from pyfiji.ij1.shortfall import NotTranscribed
    try:                                                          # :1480-1482
        interp.run_with_argument(code, None)
    except NotTranscribed:
        raise
    except Exception:
        pass
    finally:
        if interp.was_error():
            (
                Interpreter.instance,
                macro_module.batch_mode,
                Interpreter.imageTable,
                Interpreter.imageActivations,
                temp_imp,
            ) = saved_state
            WindowManager.set_temp_current_image(temp_imp)
    if interp.was_error():                                        # :1483-1484
        return False

    column_in_use = [False] * len(column_names)                   # :1486
    new_columns: list[str] = []                                   # :1487
    variables = [
        interp.pgm.table[interp.stack[i].symTabIndex].str
        for i in range(interp.topOfStack + 1)
    ]                                                             # :1488 (`Interpreter.getVariableNames`)
    for variable in variables:                                    # :1489-1497
        try:
            col_num = column_names.index(variable)                # :1490
        except ValueError:
            col_num = -1
        if col_num >= 0:                                          # :1491-1492
            column_in_use[col_num] = variable in macro_code
        elif variable and variable[0].isupper():                  # :1493-1496
            if variable not in new_columns:
                rt.get_free_column(variable)
                new_columns.append(variable)
    new_column_indices = [rt.get_column_index(c) for c in new_columns]  # :1498-1501

    for row in range(rt.size()):                                  # :1503-1534
        for col in range(len(column_headings)):                   # :1504-1514
            if column_in_use[col]:
                if column_indices[col] < 0:
                    lbl = rt._row_labels[row] if rt._row_labels is not None else None
                    _set_interp_variable_str(interp, column_names[col], lbl)
                else:
                    v = rt.get_value_as_double(column_indices[col], row)
                    interp.set_variable(column_names[col], v)
        interp.set_variable("row", float(row))                    # :1515
        try:
            interp.run(pc_start)                                  # :1516
        except NotTranscribed:
            raise
        except Exception:
            pass
        finally:
            if interp.was_error():
                (
                    Interpreter.instance,
                    macro_module.batch_mode,
                    Interpreter.imageTable,
                    Interpreter.imageActivations,
                    temp_imp,
                ) = saved_state
                WindowManager.set_temp_current_image(temp_imp)
        if interp.was_error():                                    # :1517-1518
            return False
        for col in range(len(column_names)):                      # :1519-1529
            if column_in_use[col]:
                if column_indices[col] < 0:
                    rt._row_labels[row] = _get_variable_as_string(interp, column_names[col])
                else:
                    rt.set_value(column_indices[col], row, interp.get_variable(column_names[col]))
        for i, col_idx in enumerate(new_column_indices):          # :1530-1533
            rt.set_value(col_idx, row, interp.get_variable(new_columns[i]))
    return True                                                   # :1535


def _apply_macro_to_table(func) -> None:
    """`Functions.applyMacroToTable()`, `Functions.java:7460-7471`."""
    macro_code = func.get_first_string()                          # :7461
    title = func.get_title()                                      # :7462
    if macro_code == "Results":                                   # :7463-7466
        macro_code = title
        title = "Results"
    rt = get_results_table(func, title)                           # :7467
    _apply_macro_on_rt(rt, macro_code)                            # :7468
    _show_table(func, rt, rt.get_title())                         # :7469
    return None                                                   # :7470


def _sort_table(func) -> None:
    """`Functions.sortTable()`, `Functions.java:7551-7561`."""
    column = func.get_first_string()                              # :7552
    rt = get_results_table(func, func.get_title())                # :7553
    try:                                                          # :7554-7558
        rt.sort(column)                                           # :7555
    except (ValueError, TypeError) as e:                          # :7556-7557
        func.interp.error(str(e))
    _show_table(func, rt, rt.get_title())                         # :7559
    return None


def _save_table(func) -> None:
    """`Functions.saveTable()`, `Functions.java:7563-7574`."""
    path = func.get_first_string()                                # :7564
    rt = get_results_table(func, func.get_title())                # :7565
    try:                                                          # :7566-7572
        rt.save_as(path)
    except Exception as e:
        msg = str(e)
        if not msg.startswith("Macro canceled"):
            func.interp.error(msg)
    return None


def _open_table(func) -> None:
    """`Functions.openTable()`, `Functions.java:7576-7591`."""
    from pyfiji.ij1.results_table import ResultsTable

    path = func.get_first_string()                                # :7577
    title = func.get_title()                                      # :7578
    if title is None:                                             # :7579-7580
        title = pathlib.PurePath(path).name
    rt = None
    try:                                                          # :7582-7588
        rt = ResultsTable.open(path)
    except Exception as e:
        msg = str(e)
        if not msg.startswith("Macro canceled"):
            func.interp.error(msg)
    if rt is not None:                                            # :7589
        _show_table(func, rt, title)
    return None


def _get_all_headings(func) -> Variable:
    """`Functions.getAllHeadings()`, `Functions.java:7593-7603`."""
    from pyfiji.ij1.results_table import DEFAULT_HEADINGS

    func.interp.get_parens()                                      # :7594
    return Variable(0, 0.0, "\t".join(DEFAULT_HEADINGS))          # :7595-7602


def _rename_results(func) -> None:
    """`Functions.renameResults()`, `Functions.java:6733-6750`, `IJ.renameResults()`, `IJ.java:644-675`."""
    from pyfiji.ij1 import analyzer
    from pyfiji.ij1.ij import IJ

    arg1 = func.get_first_string()                                # :6734
    arg2 = None                                                   # :6735
    if func.interp.next_token() == ord(')'):                      # :6736-6739
        func.interp.get_right_paren()
    else:
        arg2 = func.get_last_string()
    if func.resultsPending:                                       # :6740-6745
        rt = analyzer.get_results_table()
        if rt is not None and rt.size() > 0:
            rt.show("Results")
        func.resultsPending = False
    if arg2 is not None:                                          # :6746-6747
        old_title, new_title = arg1, arg2
        rt = _get_rt(func, old_title)
        if rt is None and old_title == "Results":
            rt = analyzer.get_results_table()
        if rt is None:
            IJ.error("Rename", f'"{old_title}" not found')
            return
    else:                                                         # :6748-6749
        new_title = arg1
        rt = _get_rt(func, None)
        if rt is None:
            rt = analyzer.get_results_table()
        old_title = rt.get_title() or "Results"
    if old_title == "Results":
        IJ.set_text_panel(None)
        analyzer.set_unsaved_measurements(False)
        analyzer.set_results_table(None)
        analyzer.reset_counter()
    else:
        _NAMED_TABLES.pop(old_title, None)
    _show_table(func, rt, new_title)


def _resolve_table_panel(func, rt):
    """Return `(title, target, is_text_panel)` for table selection built-ins.

    Uses the displayed `TextPanel` when a `TextWindow` frame (or `IJ.get_text_panel()` for
    `"Results"`) is attached, and falls back to `rt` for headless tables created without a
    `text_window.show_listener`.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    title = rt.get_title()
    if title is None:
        title = "Results"
    frame = WindowManager.get_frame(title)                        # :7342, :7359, :7372
    if frame is not None and text_window.is_text_window(frame):   # :7343, :7360, :7373
        return title, frame.get_text_panel(), True
    if title == "Results" and IJ._text_panel is not None:
        return title, IJ._text_panel, True
    if text_window.show_listener is None and (
        title in _NAMED_TABLES or func.currentTable is rt or rt.size() > 0
    ):
        return title, rt, False
    return title, None, False


def _set_selection(func) -> None:
    """`Functions.setSelection()`, `Functions.java:7335-7353`."""
    func.interp.get_left_paren()                                  # :7336
    from_val = func.interp.get_expression()                       # :7337
    func.interp.get_comma()                                       # :7338
    to_val = func.interp.get_expression()                         # :7339
    rt = get_results_table(func, func.get_title())                # :7340
    title, target, is_tp = _resolve_table_panel(func, rt)         # :7341-7343
    if target is not None:                                        # :7343-7350
        if from_val == -1 and to_val == -1:                       # :7345-7346
            target.reset_selection()
            if is_tp:
                rt.reset_selection()
        else:                                                     # :7347-7348
            first, last = _jint(from_val), _jint(to_val)
            target.set_selection(first, last)
            if is_tp:
                rt.set_selection(first, last)
        return None                                               # :7349
    func.interp.error(f'"{title}" table not found')               # :7351
    return None                                                   # :7352


def _get_selection_start(func) -> Variable:
    """`Functions.getSelectionStart()`, `Functions.java:7355-7366`."""
    sel_start = -1                                                # :7356
    rt = get_results_table(func, func.get_title_arg())            # :7357
    _title, target, _is_tp = _resolve_table_panel(func, rt)       # :7358-7360
    if target is not None:                                        # :7360-7364
        sel_start = target.get_selection_start()                  # :7362
        return Variable(0, float(sel_start), None)                # :7363
    return Variable(0, float(sel_start), None)                    # :7365


def _get_selection_end(func) -> Variable:
    """`Functions.getSelectionEnd()`, `Functions.java:7368-7380`."""
    sel_end = -1                                                  # :7369
    rt = get_results_table(func, func.get_title_arg())            # :7370
    title, target, _is_tp = _resolve_table_panel(func, rt)        # :7371-7373
    if target is not None:                                        # :7373-7377
        sel_end = target.get_selection_end()                      # :7375
        return Variable(0, float(sel_end), None)                  # :7376
    func.interp.error(f'"{title}" table not found')               # :7378
    return Variable(0, float(sel_end), None)                      # :7379


def _frame_loc_and_size(frame) -> tuple[int, int, int, int]:
    """Read `(x, y, width, height)` from a `TextWindow` (`QWidget`) or frame test double."""
    if hasattr(frame, "get_location"):
        loc_x, loc_y = frame.get_location()
    elif hasattr(frame, "pos"):
        pos = frame.pos()
        loc_x, loc_y = pos.x(), pos.y()
    else:
        loc_x, loc_y = frame.x(), frame.y()
    if hasattr(frame, "get_size"):
        cur_w, cur_h = frame.get_size()
    elif hasattr(frame, "size"):
        sz = frame.size()
        cur_w, cur_h = sz.width(), sz.height()
    else:
        cur_w, cur_h = frame.width(), frame.height()
    return int(loc_x), int(loc_y), int(cur_w), int(cur_h)


def _set_table_loc_and_size(func) -> None:
    """`Functions.setTableLocAndSize()`, `Functions.java:7315-7333`."""
    from pyfiji.ij1.window_manager import WindowManager

    x = func.get_first_arg()                                      # :7316
    y = func.get_next_arg()                                       # :7317
    width = func.get_next_arg()                                   # :7318
    height = func.get_next_arg()                                  # :7319
    title = func.get_title()                                      # :7320
    if title is None:                                             # :7321
        rt = get_results_table(func, title)                       # :7322
        title = rt.get_title()                                    # :7323
    frame = WindowManager.get_frame(title) if title is not None else None  # :7325
    if frame is not None:                                         # :7326
        loc_x, loc_y, cur_w, cur_h = _frame_loc_and_size(frame)   # :7327-7328
        new_x = loc_x if math.isnan(x) else _jint(x)              # :7329
        new_y = loc_y if math.isnan(y) else _jint(y)
        new_w = cur_w if math.isnan(width) else _jint(width)      # :7330
        new_h = cur_h if math.isnan(height) else _jint(height)
        if hasattr(frame, "set_location"):
            frame.set_location(new_x, new_y)
        else:
            frame.move(new_x, new_y)
        if hasattr(frame, "set_size"):
            frame.set_size(new_w, new_h)
        else:
            frame.resize(new_w, new_h)
    return None                                                   # :7332


def _table_list(func) -> None:
    """`Functions.tableList()`, `Functions.java:7300-7313` (`showHistogramTable` / `list`)."""
    from pyfiji.ij1.histogram_window import HistogramWindow
    from pyfiji.ij1.window_manager import WindowManager

    func.interp.get_parens()
    img = WindowManager.current_image                             # :7301
    is_histogram = False                                          # :7302
    if img is not None:                                           # :7303
        win = img.win                                             # :7304
        if isinstance(win, HistogramWindow):                      # :7305-7308
            win.show_list()
            is_histogram = True
        elif win is not None and isinstance(getattr(win, "window", None), HistogramWindow):
            win.window.show_list()
            is_histogram = True
    if not is_histogram:                                          # :7310-7311
        func.interp.error("No histogram window")
    return None                                                   # :7312


# ---------------------------------------------------------------------------
# `File.*` helpers, `Functions.java:4360-4440`
# ---------------------------------------------------------------------------

def do_file_pre_fold(func, name: str) -> tuple[bool, str | None]:
    """`Functions.doFile` members above `:4406`'s `new File(getStringArg())` fold.

    Returns `(handled, result)` so `Functions.do_file` keeps its exact pre/post-fold split.
    """
    from pyfiji.ij1 import open_dialog, text_window

    if name == "open":                                            # :4348-4349, openFile(:4502-4536)
        return True, _open_file(func)
    if name == "openAsRawString":                                 # :4352-4353, :4548-4587
        return True, _open_as_raw_string(func)
    if name == "close":                                           # :4358-4359, :4589-4598
        return True, _close_file(func)
    if name == "separator":                                       # :4360-4362
        func.interp.get_parens()
        return True, os.sep
    if name == "directory":                                       # :4363-4366
        func.interp.get_parens()
        last_dir = open_dialog.get_last_directory()
        return True, last_dir if last_dir is not None else ""
    if name == "name":                                            # :4367-4370
        func.interp.get_parens()
        last_name = open_dialog.get_last_name()
        return True, last_name if last_name is not None else ""
    if name == "nameWithoutExtension":                            # :4371-4373, :4455-4462
        func.interp.get_parens()
        last_name = open_dialog.get_last_name()
        if last_name is None:
            return True, ""
        dot_idx = last_name.rfind(".")
        if dot_idx >= 0 and (len(last_name) - dot_idx) <= 5:
            last_name = last_name[:dot_idx]
        return True, last_name
    if name == "rename":                                          # :4374-4380
        p1 = func.get_first_string()
        p2 = func.get_last_string()
        if p1 in ("0", "NaN") or p2 in ("0", "NaN"):              # checkPath(:4464-4471)
            func.interp.error("Invalid path")
            return True, "0"
        try:
            os.replace(p1, p2)
            return True, "1"
        except OSError:
            return True, "0"
    if name == "copy":                                            # :4381-4387
        p1 = func.get_first_string()
        p2 = func.get_last_string()
        try:
            if not os.path.exists(p1):
                func.interp.error("Source file does not exist")
            else:
                shutil.copyfile(p1, p2)
        except OSError as e:
            func.interp.error(str(e))
        return True, None
    if name in ("append", "saveString"):                          # :4388-4395, `IJ.java:2190-2217`
        text = func.get_first_string()
        path = func.get_last_string()
        if not path:                                              # IJ.java:2202-2207
            from pyfiji.ij1.save_dialog import SaveDialog

            msg = "Append String..." if name == "append" else "Save String..."
            sd = SaveDialog(msg, "Untitled", ".txt")
            fname = sd.get_file_name()
            if fname is None:
                return True, None
            path = (sd.get_directory() or "") + fname
        payload = (text + "\n") if name == "append" else text
        mode = "a" if name == "append" else "w"
        try:
            # `IJ.java:2210-2212`: `BufferedWriter(new FileWriter(path, append)).write(string)`
            # writes `\n` verbatim without platform CRLF translation.
            with open(
                path, mode, encoding=text_window.PLATFORM_CHARSET,
                errors="replace", newline="",
            ) as fh:
                fh.write(payload)
        except OSError as e:
            func.interp.error(str(e))
        return True, None
    if name.startswith("setDefaultDir"):                          # :4396-4398
        open_dialog.set_default_directory(func.get_string_arg())
        return True, None
    if name.startswith("getDefaultDir"):                          # :4399-4401
        # 1.54p consumes no parens here, so `File.getDefaultDir()` fails at the `)`.
        default_dir = open_dialog.get_default_directory()
        return True, default_dir if default_dir is not None else ""
    if name == "openSequence":                                    # :4402-4405, :4444-4453
        _open_sequence(func)
        return True, None
    return False, None


def _open_file(func) -> str:
    """`Functions.openFile()`, `Functions.java:4502-4536` (`File.open`)."""
    from pyfiji.ij1.save_dialog import SaveDialog

    if func.writer is not None:                                   # :4503-4506
        func.interp.error("Currently, only one file can be open at a time")
        return ""
    path = func.get_first_string()                                # :4507
    default_name = None                                           # :4508
    if func.interp.next_token() == ord(')'):                      # :4509-4510
        func.interp.get_right_paren()
    else:                                                         # :4511-4512
        default_name = func.get_last_string()
    if path == "" or default_name is not None:                    # :4513-4518
        title = path if default_name is not None else "openFile"
        default_name = default_name if default_name is not None else "log.txt"
        sd = SaveDialog(title, default_name, ".txt")
        if sd.get_file_name() is None:
            return ""
        path = sd.get_directory() + sd.get_file_name()
    else:                                                         # :4519-4525
        if os.path.exists(path) and not path.endswith(
            (".txt", ".java", ".xls", ".csv", ".tsv", ".ijm", ".html", ".htm")
        ):
            func.interp.error("File exists and suffix is not '.txt', '.java', etc.")
    try:                                                          # :4526-4530
        # `newline=""`: `print(f, s)` (`:3673-3677`) chooses the line ending itself —
        # `writer.print` leaves a trailing `\n` raw — so the stream must not translate it.
        func.writer = open(path, "w", encoding="utf-8", errors="replace", newline="")
    except OSError as e:                                          # :4531-4534
        func.interp.error(f'File open error \n"{e}"\n')
        return ""
    return "~0~"                                                  # :4535


def _close_file(func) -> None:
    """`Functions.closeFile()`, `Functions.java:4589-4598` (`File.close`)."""
    f = func.get_string_arg()                                     # :4590
    if f != "~0~":                                                # :4591-4592
        func.interp.error("Invalid file variable")
    if func.writer is not None:                                   # :4593-4596
        try:
            func.writer.flush()
            func.writer.close()
        finally:
            func.writer = None
    return None                                                   # :4597


def _open_as_raw_string(func) -> str:
    """`Functions.openAsRawString()`, `Functions.java:4548-4587`."""
    from pyfiji.ij1.open_dialog import OpenDialog

    max_bytes = 5000                                              # :4549
    path = func.get_first_string()                                # :4550
    specified_max = False                                         # :4551
    if func.interp.next_token() == ord(','):                      # :4552-4555
        max_bytes = _jint(func.get_next_arg())
        specified_max = True
    func.interp.get_right_paren()                                 # :4556
    if path == "":                                                # :4557-4563
        od = OpenDialog("Open As String", "")
        directory = od.get_directory()
        name = od.get_file_name()
        if name is None:
            return ""
        path = directory + name
    if not os.path.exists(path):                                  # :4565-4567
        func.interp.error("File not found")
    try:                                                          # :4568-4582
        file_len = os.path.getsize(path)                          # :4570
        if max_bytes > file_len or (path.endswith(".txt") and not specified_max):  # :4571-4572
            max_bytes = file_len
        if max_bytes < 0:
            raise ValueError(str(max_bytes))
        with open(path, "rb") as fh:                              # :4573-4577
            raw = fh.read(max_bytes)
        return raw.decode("latin-1")                              # :4578-4581
    except (OSError, ValueError) as e:                            # :4583-4585
        func.interp.error(f'File open error \n"{e}"\n')
    return ""


def _get_number_from_list(list_str: str | None, key: str, default_value: float) -> float:
    """`Tools.getNumberFromList(String, String, double)`, `Tools.java:395-404`."""
    from pyfiji.ij1.variable import _java_parse_double

    if list_str is None:                                          # :396
        return default_value
    idx = list_str.find(key)                                      # :397
    if idx < 0:                                                   # :398
        return default_value
    start = idx + len(key)                                        # :399
    n = start                                                     # :400
    while n < len(list_str) and list_str[n] not in " \t\n\r,;":   # :401
        n += 1
    value = _java_parse_double(list_str[start:n])                 # :402
    return default_value if math.isnan(value) else value          # :403


def _open_sequence(func) -> None:
    """`Functions.openSequence()` + `FolderOpener.open()`, `:4444-4453`, `FolderOpener.java:65-71, 90-108`."""
    from pyfiji.ij1 import macro as macro_module
    from pyfiji.ij1.folder_opener import FolderOpener

    path = func.get_first_string()                                # :4445
    options = ""                                                  # :4446
    if func.interp.next_token() == ord(','):                      # :4447-4448
        options = func.get_next_string()
    func.interp.get_right_paren()                                 # :4449

    fo = FolderOpener()                                           # `FolderOpener.java:66`
    if options:                                                   # `FolderOpener.setOptions`, `:90-108`
        fo.open_as_virtual_stack = ("virtual" in options) or ("use" in options)
        if "noMetaSort" in options:
            fo.sort_by_meta_data = False
        fo.bit_depth = _jint(_get_number_from_list(options, "bitdepth=", 0.0))
        fo.filter = macro_module.get_value(options, "filter", "")
        fo.start = _jint(_get_number_from_list(options, "start=", 1.0))
        fo.step = _jint(_get_number_from_list(options, "step=", 1.0))
        fo.scale = _get_number_from_list(options, "scale=", 100.0)
        fo.n_files = _jint(_get_number_from_list(options, "count=", 0.0))
        if " open" in options:
            fo.open_as_separate_images = True
            fo.open_as_virtual_stack = True
    imp = fo.run(path)                                            # :69 -> :4450
    if imp is not None and path != "":                            # :4451-4452
        imp.show()


def _java_file_parent(path: str) -> str | None:
    """`new java.io.File(path).getParent()` (`Functions.java:4407, :4419, :4424`).

    Java's `File` strips trailing separators and normalizes path separators before
    computing `getParent()`, so `File.getParent("/a/b/")` returns the parent of `b`
    rather than `/a/b`, and roots / bare filenames return `None`. Cross-platform:
    uses `ntpath` when a Windows-style backslash path is passed on POSIX.
    """
    if not path:
        return None
    if "\\" in path and "/" not in path:
        import ntpath
        norm = ntpath.normpath(path)
        parent = ntpath.dirname(norm)
    else:
        norm = os.path.normpath(path)
        parent = os.path.dirname(norm)
    if not parent or parent == norm:
        return None
    return parent


def _java_file_name(path: str) -> str:
    """`new java.io.File(path).getName()` (`Functions.java:4407, 4411, 4417`).

    Cross-platform: normalizes both `/` and `\\` separators, strips trailing
    separators, and strips a Windows drive prefix (`C:` / `C:\\`) so Windows
    and POSIX paths behave identically on every OS.
    """
    if not path:
        return ""
    norm = path.replace("\\", "/").rstrip("/")
    if not norm:
        return ""
    if len(norm) >= 2 and norm[1] == ":" and norm[0].isalpha():
        norm = norm[2:]
        if not norm:
            return ""
    idx = norm.rfind("/")
    return norm[idx + 1:] if idx >= 0 else norm


def do_file_post_fold(func, name: str, path: str) -> tuple[bool, str | None]:
    """`Functions.doFile` members below `:4406`'s `new File(getStringArg())` fold."""
    if name in ("getLength", "length"):                           # :4408-4409
        try:
            return True, str(os.path.getsize(path)) if os.path.exists(path) else "0"
        except OSError:
            return True, "0"
    if name == "getNameWithoutExtension":                         # :4410-4415
        name2 = _java_file_name(path)                             # :4411
        dot_idx = name2.rfind(".")                                # :4412
        if dot_idx >= 0:                                          # :4413
            name2 = name2[:dot_idx]                               # :4414
        return True, name2                                        # :4415
    if name == "getName":                                         # :4416-4417
        return True, _java_file_name(path)                        # :4417
    if name == "getDirectory":                                    # :4418-4420
        parent = _java_file_parent(path)
        return True, (parent.replace("\\", "/") + "/") if parent is not None else ""
    if name == "getAbsolutePath":                                 # :4421-4422
        return True, os.path.abspath(path)
    if name == "getParent":                                       # :4423-4424
        return True, _java_file_parent(path)
    if name == "exists":                                          # :4425-4426
        return True, "1" if os.path.exists(path) else "0"
    if name == "isDirectory":                                     # :4427-4428
        return True, "1" if os.path.isdir(path) else "0"
    if name == "isFile":                                          # :4429-4430
        return True, "1" if os.path.isfile(path) else "0"
    if name in ("makeDirectory", "mkdir"):                        # :4431-4432
        try:
            os.mkdir(path)
        except OSError:
            pass
        return True, None
    if name == "lastModified":                                    # :4433-4434
        try:
            ms = int(os.path.getmtime(path) * 1000)
        except OSError:
            ms = 0
        return True, str(ms)
    if name == "dateLastModified":                                # :4435-4436
        try:
            ts = os.path.getmtime(path)
        except OSError:
            ts = 0.0
        return True, datetime.fromtimestamp(ts).strftime("%a %b %d %H:%M:%S %Y")
    if name == "delete":                                          # :4437-4438
        try:
            if os.path.isdir(path):
                os.rmdir(path)
            else:
                os.remove(path)
            return True, "1"
        except OSError:
            return True, "0"
    return False, None
