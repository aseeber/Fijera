"""TRANSCRIPTION — ij/process/AutoThresholder.java: its method names, and **three of seventeen**.

The class is seventeen histogram algorithms behind one dispatch (`getThreshold(Method, int[])`,
`:41-91`). [#154](https://github.com/aseeber/PyFiji/issues/154) needed only the *list of their
names*, because `Thresholder` publishes it as a static and then draws it in a dialog:

    public static final String[] methods = AutoThresholder.getMethods();   // Thresholder.java:17
    gd.addChoice("Method:", methods, method);                              // Thresholder.java:74

So the seventeen strings are user-visible surface — a drop-down a click reads — while the
seventeen algorithms behind them were reached only through `setAutoThreshold`, which every
`Thresholder` arm that calls it is refused (`thresholder`'s `convert_stack_to_binary`,
`auto_threshold` and `update_threshold`). **That asymmetry was the module**, and
[#555](https://github.com/aseeber/PyFiji/issues/555) moved the split by two names.

THE SPLIT IS NOW WHERE AN *ORACLE* STOPS, WHICH IS NOT WHERE THE NAMES STOP
===========================================================================
`Image ▸ Adjust ▸ Threshold...` lands with a drop-down of seventeen and a measured cell for
**one** of them. `command-effects.tsv:158` records `img.thr=51-199>98-255` on the 8-bit
specimen, and that `98` is the whole of this module's evidence: it is `threshold+1` where
`threshold` is what `Default` returns for the histogram of the specimen's roi, so a port of
`defaultIsoData` that is wrong by one bin fails a committed cell.

`Otsu` (`:850-904`) is checked against the Java IEEE-754 `double` arithmetic of its 55-line
method, while the other fourteen have **no such number anywhere in this tree**. Porting them
would be opportunities for a silent arithmetic defect with nothing to catch one, so the
fourteen that nothing reaches refuse by name inside `get_threshold`'s switch and the
four that are reached are built:

    Default      :100-123   defaultIsoData — the "Threshold" widget's own modified IsoData
    IJ_IsoData   :126-163   IJIsoData — what Default calls, and a Method in its own right
    (bilevel)    :166-188   the short-circuit above the switch, for every method
    Otsu         :850-904   Otsu — between-class-variance maximum over the normalized histogram

`bilevel` is not one of the seventeen and is not optional: `:46-48` runs it **before** the
switch on every call, and a histogram with one or two non-empty bins never reaches an
algorithm at all. A binary mask is exactly that histogram, which is why this is the arm
`Thresholder`'s own callers would hit first.

`Default` and `IJ_IsoData` are two of the seventeen and are *not* the same algorithm —
`getThreshold` maps `Default` to `defaultIsoData` (`:47`), which **damps the mode bin** and
then calls `IJIsoData`, where `IJ_IsoData` calls `IJIsoData` on the histogram as it stands
(`:48`). Naming both matters here because `Thresholder`'s dialog defaults to `methods[0]`,
which is `Default`, and its own `convertStackToBinary` then tests `method.equals("Default")`
to pick `ISODATA2` instead (`Thresholder.java:362-365`) — a third spelling of nearly the
same idea, in the one class that reads two of them.

`IJDefault` (`:188-224`) is a fourth, `public static`, and is **not** `defaultIsoData`: it
is the same loop without the two sentinel bins being zeroed, it has no caller in ij1's own
tree, and it is not transcribed. The near-identical names are ij1's.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import image_plus
from pyfiji.ij1.shortfall import NotTranscribed

#: `AutoThresholder.Method`, `:11-29` — the enum's constants **in declaration order**, which
#: is the order `getMethods()` returns and therefore the order the drop-down lists. Java's
#: `Method.values()` is declaration order by specification, so this is a transcription of the
#: source's line order and not an alphabetisation of it: `Default` first (which is what
#: `Thresholder.methods[0]` means), then `Huang`, and `IJ_IsoData` before `Li` rather than
#: after `Intermodes`, because the underscore never enters the comparison.
METHODS = (
    "Default",              # :12
    "Huang",                # :13
    "Intermodes",           # :14
    "IsoData",              # :15
    "IJ_IsoData",           # :16
    "Li",                   # :17
    "MaxEntropy",           # :18
    "Mean",                 # :19
    "MinError",             # :20
    "Minimum",              # :21
    "Moments",              # :22
    "Otsu",                 # :23
    "Percentile",           # :24
    "RenyiEntropy",         # :25
    "Shanbhag",             # :26
    "Triangle",             # :27
    "Yen",                  # :28
)


def get_methods() -> tuple[str, ...]:
    """getMethods, `:31-39` — the enum's names, memoised in ij1 and constant here.

        if (mStrings==null) {
            Method[] mVals = Method.values();
            mStrings = new String[mVals.length];
            for (int i=0; i<mVals.length; i++) mStrings[i] = mVals[i].name();
        }
        return mStrings;

    **ij1 hands back the array itself rather than a copy**, so a caller could reorder the
    drop-down of every threshold dialog in the session. `Thresholder.methods` is `static
    final` and nothing in the tree writes through it, so the aliasing is unexploited — a
    tuple here says the same thing by making it impossible, which is the one deliberate
    divergence in this file.
    """
    return METHODS


#: `:9`, `private boolean bilevelSubractOne = true` — ij1's spelling of *subtract*, kept.
#: A field of the `AutoThresholder` **object**, written by `setBilevelSubractOne` (`:1385`)
#: from `ImageProcessor.setAutoThreshold`'s `addOne` and never reset, so a second call on the
#: same thresholder inherits the first's. This module is functions, so it is a default
#: argument instead and the inheritance cannot happen — the one divergence in the file, and
#: unobservable because `setAutoThreshold` builds a fresh `AutoThresholder` every call
#: (`ImageProcessor.java:647`).
BILEVEL_SUBTRACT_ONE = True

#: The three of `METHODS` whose arithmetic is here. Derived nowhere — it is the decision — and
#: read by `get_threshold`'s switch and by `tests/test_auto_thresholder.py`, which asserts
#: that every other name in `METHODS` refuses and that these three do not.
BUILT_METHODS = ("Default", "IJ_IsoData", "Otsu")


def bilevel(data, subtract_one: bool = BILEVEL_SUBTRACT_ONE) -> int:
    """bilevel, `:166-188` — the short circuit **above** the switch, and above every method.

        int firstNonZero=-1, secondNonZero=-1;
        int nonZeroCount = 0;
        for (int i=0; i<data.length; i++) {
            int count = data[i];
            if (count>0) {
                nonZeroCount++;
                if (nonZeroCount>2) return -1;
                ...

    A histogram with **one or two** occupied bins returns the *second* of them (or the only
    one) less `bilevelSubractOne`, and `-1` otherwise. `:46-48` runs this first on every
    call, so a binary mask — two bins — never reaches an algorithm, and neither does a
    constant image.

    **The early `return -1` at `nonZeroCount>2` is what makes it cheap**: it is the third
    occupied bin and not the end of the array, so the common case stops within a few bins of
    the start. Transcribed as the loop ij1 writes rather than as a `numpy.count_nonzero`,
    because the two disagree on cost and the loop is the thing a reader checks.

    The `-1` when `subtract_one` is true can send the answer **below zero** on a histogram
    whose only occupied bin is 0 — an all-black image answers `-1`, which `:47`'s
    `threshold>=0` test then rejects, so the value falls through to the switch. That is ij1's
    behaviour and not a guard: the sentinel for *not bilevel* and the legitimate answer for
    *bin zero, minus one* are the same number.
    """
    first_non_zero = -1                                              # :167
    second_non_zero = -1
    non_zero_count = 0                                               # :168
    for i in range(len(data)):                                       # :169
        if data[i] > 0:                                              # :171
            non_zero_count += 1                                      # :172
            if non_zero_count > 2:                                   # :173
                return -1
            if first_non_zero == -1:                                 # :174-175
                first_non_zero = i
            else:                                                    # :176-177
                second_non_zero = i
    if non_zero_count == 1:                                          # :181-182
        return first_non_zero - (1 if subtract_one else 0)
    if non_zero_count == 2:                                          # :183-184
        return second_non_zero - (1 if subtract_one else 0)
    return -1                                                        # :186


def ij_iso_data(data) -> int:
    """IJIsoData, `:126-163` — *"the original ImageJ IsoData implementation"*, **and it
    mutates its argument twice**.

        int count0 = data[0];
        data[0] = 0;        //set to zero so erased areas aren't included
        int countMax = data[maxValue];
        data[maxValue] = 0;

    The first and last bins are zeroed for the duration and put back on **both** exits
    (`:140`, `:159`), so the net effect on the caller's array is nothing — but only if both
    exits are taken. A list is mutated in place here rather than copied, because that
    restoration is the behaviour a reader has to be able to check and a copy would make the
    two assignments unobservable.

    ij1's comment says why bin 0 goes: an *erased* area is background filled with zeros, and
    counting it would drag the isodata mean down to it.

    **`inc` is computed and never read** (`:147`, `int inc = Math.max(max/40, 1)`). It is the
    progress-bar step of an earlier version; `IJDefault:168` has the same dead line. Written
    here, with no reader, because a transcription that silently drops a statement is one a
    `git diff` against ij1 cannot be taken of.

    The `min>=max` arm returns `data.length/2` — **128 for a 256-bin histogram**, which is
    the answer for a constant image that `bilevel` did not catch (it catches every one, so
    this arm is reached only when the first and last bins were the only occupied ones and
    zeroing them emptied the histogram).
    """
    max_value = len(data) - 1                                        # :129
    count0 = data[0]                                                 # :131
    data[0] = 0                                                      # :132
    count_max = data[max_value]                                      # :133
    data[max_value] = 0                                              # :134
    minimum = 0                                                      # :135
    while data[minimum] == 0 and minimum < max_value:                # :136-137
        minimum += 1
    maximum = max_value                                              # :138
    while data[maximum] == 0 and maximum > 0:                        # :139-140
        maximum -= 1
    if minimum >= maximum:                                           # :141
        data[0] = count0                                             # :142
        data[max_value] = count_max
        return len(data) // 2                                        # :143-144
    moving_index = minimum                                           # :146
    _inc = max(maximum // 40, 1)                                     # :147 — no reader
    while True:                                                      # :148, a do/while
        sum1 = sum2 = sum3 = sum4 = 0.0                              # :149
        for i in range(minimum, moving_index + 1):                   # :150-153
            sum1 += float(i) * data[i]
            sum2 += data[i]
        for i in range(moving_index + 1, maximum + 1):               # :154-157
            sum3 += float(i) * data[i]
            sum4 += data[i]
        result = (sum1 / sum2 + sum3 / sum4) / 2.0                   # :158
        moving_index += 1                                            # :159
        if not ((moving_index + 1) <= result and moving_index < maximum - 1):
            break                                                    # :160
    data[0] = count0                                                 # :161
    data[max_value] = count_max
    return image_plus.java_round_to_int(result)                      # :162


def default_iso_data(data) -> int:
    """defaultIsoData, `:100-123` — *"the modified IsoData method used by the 'Threshold'
    widget in 'Default' mode"*, and the modification is **one bin**.

        int hmax = maxCount;
        if ((hmax>(maxCount2*2)) && (maxCount2!=0)) {
            hmax = (int)(maxCount2 * 1.5);
            data2[mode] = hmax;
        }
        return IJIsoData(data2);

    A single spike — a background bin holding more than twice the second-highest — is pulled
    down to 1.5× the runner-up before the isodata loop sees it, so one flat region cannot
    drag the threshold onto itself. `ThresholdPlot.setHistogram` (`ThresholdAdjuster.java:
    1123-1131`) does the **same** damping for the *drawing*, at `1.5`/`1.2` rather than
    `2`/`1.5` — two different rules for two different jobs, which is why neither can be
    factored into the other.

    **It copies where `ij_iso_data` mutates** (`:102-103`, `data2[i] = data[i]`), so the
    caller's histogram is never damped. That asymmetry is the reason both functions can be
    called on the same array in either order.

    `maxCount2!=0` is the guard for a one-bin histogram, which cannot be reached through
    `get_threshold` because `bilevel` catches it first — and is reached when this function is
    called directly, which `tests/test_auto_thresholder.py` does.
    """
    n = len(data)                                                    # :102
    data2 = [int(v) for v in data]                                   # :103, :106
    mode = 0                                                         # :104
    max_count = 0
    for i in range(n):                                               # :105-111
        if data2[i] > max_count:                                     # :107
            max_count = data2[i]                                     # :108-109
            mode = i
    max_count2 = 0                                                   # :113
    for i in range(n):                                               # :114-117
        if data2[i] > max_count2 and i != mode:                      # :115
            max_count2 = data2[i]                                    # :116
    hmax = max_count                                                 # :118
    if hmax > max_count2 * 2 and max_count2 != 0:                    # :119
        hmax = int(max_count2 * 1.5)                                 # :120
        data2[mode] = hmax                                           # :121
    return ij_iso_data(data2)                                        # :122


def otsu(data) -> int:
    """Otsu, `:850-904` — M. Emre Celebi's between-class-variance sweep, ported by G. Landini.

        int threshold = Integer.MIN_VALUE;
        double max_bcv = 0.0;
        for (ih = 0; ih < data.length; ih++) {
            bcv = total_mean * cnh[ih] - mean[ih];
            bcv *= bcv / (cnh[ih] * (1.0 - cnh[ih]));
            if (max_bcv < bcv) { max_bcv = bcv; threshold = ih; }
        }

    Java's `double` division at `:869` (`1.0 / (double) num_pixels`) and `:896`
    (`bcv / (cnh[ih] * (1.0 - cnh[ih]))`) yields IEEE-754 `NaN` or `±Infinity` rather than
    raising when the denominator is `0.0` (before the first occupied bin, where `cnh[ih]`
    is `0.0`, and from the last occupied bin onward, where `1.0 - cnh[ih]` is `0.0`), and
    `max_bcv < bcv` (`:898`) is `False` for `NaN`. If `max_bcv < bcv` is never true (for
    example, an all-zero array handed directly to `otsu`), `:891`'s `Integer.MIN_VALUE`
    (`-2147483648`) is returned untouched.
    """
    n = len(data)
    _threshold = -1                                                  # :856 — overwritten at :891
    num_pixels = 0                                                   # :857
    cnh = [0.0] * n                                                  # :861
    mean = [0.0] * n                                                 # :862
    histo = [0.0] * n                                                # :863
    for ih in range(n):                                              # :866-867
        num_pixels = num_pixels + int(data[ih])
    term = 1.0 / float(num_pixels) if num_pixels != 0 else float("inf")  # :869
    for ih in range(n):                                              # :872-874
        histo[ih] = term * float(data[ih])
    cnh[0] = histo[0]                                                # :877
    for ih in range(1, n):                                           # :878-880
        cnh[ih] = cnh[ih - 1] + histo[ih]
    mean[0] = 0.0                                                    # :882
    for ih in range(1, n):                                           # :884-886
        mean[ih] = mean[ih - 1] + float(ih) * histo[ih]
    total_mean = mean[n - 1]                                         # :888
    threshold = -2147483648                                          # :891, Integer.MIN_VALUE
    max_bcv = 0.0                                                    # :892
    for ih in range(n):                                              # :894-902
        bcv = total_mean * cnh[ih] - mean[ih]                        # :895
        denom = cnh[ih] * (1.0 - cnh[ih])                            # :896
        quot = (bcv / denom if denom != 0.0 else
                (float("nan") if bcv == 0.0 or math.isnan(bcv) else
                 math.copysign(float("inf"), bcv) * math.copysign(1.0, denom)))
        bcv *= quot
        if max_bcv < bcv:                                            # :898-901
            max_bcv = bcv
            threshold = ih
    return threshold                                                 # :903


def get_threshold(method: str, histogram, subtract_one: bool = BILEVEL_SUBTRACT_ONE) -> int:
    """getThreshold, `:43-88` — the dispatch, with **three of seventeen arms built**.

        if (histogram==null) throw new IllegalArgumentException("Histogram is null");
        int threshold = bilevel(histogram);
        if (threshold>=0) return threshold;
        int minbin=0, maxbin=-1;
        int[] histogram2 = histogram;
        if (histogram.length>256) { ...crop to the occupied range... }
        switch (method) { ...seventeen... }
        if (threshold==-1) threshold = 0;
        threshold += minbin;

    **The crop is only for a 16-bit histogram** and it is written the way ij1 writes it,
    which is backwards and works: `maxbin` is taken by a **forward** walk keeping the last
    hit and `minbin` by a **backward** walk keeping the last hit, so the two loops are each
    the other's obvious spelling and both land on the right bin. `minbin` starts at `-1` in
    that branch and at `0` outside it, which is the one place the sentinel matters — an
    empty 16-bit histogram leaves `minbin` at `-1` and shifts the answer down by one.

    **Fourteen names refuse and three do not.** The module docstring is the argument; the
    short form is that `command-effects.tsv:158` grades `Default` end to end (and `IJ_IsoData`
    because `Default` calls it), `Otsu` is checked against `:850-904`, and the other fourteen
    are absences this port can name rather than arithmetic it can check.

    `subtract_one` is `setBilevelSubractOne`'s argument (`:1385`), which
    `ImageProcessor.setAutoThreshold` sets from `addOne` immediately before this call
    (`ImageProcessor.java:648`). ij1 keeps it on the thresholder object; see
    `BILEVEL_SUBTRACT_ONE`.
    """
    if histogram is None:                                            # :44-45
        raise ValueError("Histogram is null")
    threshold = bilevel(histogram, subtract_one)                     # :46
    if threshold >= 0:                                               # :47-48
        return threshold
    min_bin = 0                                                      # :49
    max_bin = -1
    histogram2 = list(histogram)                                     # :50
    if len(histogram) > 256:                                         # :51
        min_bin = -1                                                 # :52
        for i in range(len(histogram)):                              # :53-55
            if histogram[i] > 0:
                max_bin = i
        for i in range(len(histogram) - 1, -1, -1):                  # :56-58
            if histogram[i] > 0:
                min_bin = i
        histogram2 = [0] * ((max_bin - min_bin) + 1)                 # :59
        for i in range(min_bin, max_bin + 1):                        # :60-61
            histogram2[i - min_bin] = int(histogram[i])

    if method == "Default":                                          # :65
        threshold = default_iso_data(histogram2)
    elif method == "IJ_IsoData":                                     # :66
        threshold = ij_iso_data(histogram2)
    elif method == "Otsu":                                           # :76
        threshold = otsu(histogram2)
    elif method in METHODS:                                          # :67-81
        raise NotTranscribed(
            f"AutoThresholder.{method} (ij/process/AutoThresholder.java) — one of the "
            f"{len(METHODS) - len(BUILT_METHODS)} histogram algorithms behind "
            f"AutoThresholder.Method that no measured "
            f"cell in this tree grades. command-effects.tsv:158 is the only reference "
            f"PyFiji has for any of them and it drives {BUILT_METHODS[0]!r}, which is what "
            f"Image > Adjust > Threshold...'s drop-down opens on; selecting a different "
            f"method asks for arithmetic with nothing to check it against. "
            f"len(histogram)={len(histogram)}")
    else:
        # `:92-96`'s `Method.valueOf`, which throws for a name the enum has no constant for.
        raise ValueError(f"Invalid method (\"{method}\")")
    if threshold == -1:                                              # :83-84
        threshold = 0
    return threshold + min_bin                                       # :85
