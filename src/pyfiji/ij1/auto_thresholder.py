"""TRANSCRIPTION — ij/process/AutoThresholder.java: its method names, and **all seventeen**.

The class is seventeen histogram algorithms behind one dispatch (`getThreshold(Method, int[])`,
`:41-91`). [#154](https://github.com/aseeber/PyFiji/issues/154) needed only the *list of their
names*, because `Thresholder` publishes it as a static and then draws it in a dialog:

    public static final String[] methods = AutoThresholder.getMethods();   // Thresholder.java:17
    gd.addChoice("Method:", methods, method);                              // Thresholder.java:74

[#555](https://github.com/aseeber/PyFiji/issues/555) built `Default`, `IJ_IsoData`, and
`bilevel` for `Image ▸ Adjust ▸ Threshold...` (`command-effects.tsv:158`), `Otsu` (`:850-904`)
followed for Workflow 1, and all remaining fourteen public-domain algorithms from
`ij/process/AutoThresholder.java` are transcribed here and verified against headless `jjs`
(`ij-1.54p.jar`) across fifteen reference histograms:

    Default        :100-124   defaultIsoData — the "Threshold" widget's own modified IsoData
    IJ_IsoData     :126-164   IJIsoData — what Default calls, and a Method in its own right
    (bilevel)      :166-188   the short-circuit above the switch, for every method
    Huang          :228-311   Huang's fuzzy entropy minimization
    Intermodes     :384-432   iterative 3-point smoothing to bimodal midpoint
    IsoData        :434-494   Ridler-Calvard iterative intermeans
    Li             :496-576   Li's iterative minimum cross-entropy
    MaxEntropy     :578-661   Kapur-Sahoo-Wong maximum Shannon entropy
    Mean           :663-676   Glasbey mean greyscale threshold
    MinError       :678-745   Kittler-Illingworth minimum error (MinErrorI)
    Minimum        :747-796   iterative 3-point smoothing to valley minimum
    Moments        :798-848   Tsai moment-preserving threshold
    Otsu           :850-904   Otsu between-class-variance maximum
    Percentile     :906-941   Doyle 0.5-percentile threshold
    RenyiEntropy   :944-1142  Kapur-Sahoo-Wong Renyi entropy combination (alpha = 1, 0.5, 2)
    Shanbhag       :1145-1225 Shanbhag fuzzy information measure
    Triangle       :1228-1328 Zack-Rogers-Latt triangle chord distance
    Yen            :1331-1383 Yen multilevel maximum correlation criterion

`bilevel` is not one of the seventeen and is not optional: `:46-48` runs it **before** the
switch on every call, and a histogram with one or two non-empty bins never reaches an
algorithm at all. A binary mask is exactly that histogram, which is why this is the arm
`Thresholder`'s own callers would hit first.

`Default` and `IJ_IsoData` are two of the seventeen and are *not* the same algorithm —
`getThreshold` maps `Default` to `defaultIsoData` (`:65`), which **damps the mode bin** and
then calls `IJIsoData`, where `IJ_IsoData` calls `IJIsoData` on the histogram as it stands
(`:66`). Naming both matters here because `Thresholder`'s dialog defaults to `methods[0]`,
which is `Default`, and its own `convertStackToBinary` then tests `method.equals("Default")`
to pick `ISODATA2` instead (`Thresholder.java:362-365`) — a third spelling of nearly the
same idea, in the one class that reads two of them.

`IJDefault` (`:188-224`) is a fourth, `public static`, and is **not** `defaultIsoData`: it
is the same loop without the two sentinel bins being zeroed, it has no caller in ij1's own
tree, and it is not transcribed. The near-identical names are ij1's.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import image_plus
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.java_math import int32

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

#: Java `Double.MAX_VALUE` (`1.7976931348623157e308`) and `Double.MIN_VALUE` (`4.9e-324`,
#: the smallest positive subnormal IEEE-754 double — **not** `-Double.MAX_VALUE`).
_DOUBLE_MAX_VALUE = 1.7976931348623157e+308
_DOUBLE_MIN_VALUE = 5e-324
_DBL_EPSILON = 2.220446049250313e-16


def _jdiv(a: float, b: float) -> float:
    """Java IEEE-754 `double` division `a / b`, yielding `NaN` or `±Infinity` on `b == 0.0`."""
    if b != 0.0:
        return a / b
    if a == 0.0 or math.isnan(a):
        return float("nan")
    return math.copysign(float("inf"), a) * math.copysign(1.0, b)


def _jlog(x: float) -> float:
    """Java `Math.log(double)` — `-Infinity` at `0.0`, `NaN` for `x < 0` or `NaN`."""
    if math.isnan(x) or x < 0.0:
        return float("nan")
    if x == 0.0:
        return float("-inf")
    if math.isinf(x):
        return float("inf")
    return math.log(x)


def _jlog10(x: float) -> float:
    """Java `Math.log10(double)` — `-Infinity` at `0.0`, `NaN` for `x < 0` or `NaN`."""
    if math.isnan(x) or x < 0.0:
        return float("nan")
    if x == 0.0:
        return float("-inf")
    if math.isinf(x):
        return float("inf")
    return math.log10(x)


def _jsqrt(x: float) -> float:
    """Java `Math.sqrt(double)` — `NaN` for `x < 0` or `NaN`."""
    if math.isnan(x) or x < 0.0:
        return float("nan")
    return math.sqrt(x)


def _jint(x: float) -> int:
    """Java narrowing primitive conversion `(int) double` (JLS §5.1.3)."""
    if math.isnan(x):
        return 0
    if x >= 2147483647.0:
        return 2147483647
    if x <= -2147483648.0:
        return -2147483648
    return int(x)


def _jfloor_int(x: float) -> int:
    """Java `(int) Math.floor(double)`."""
    if not math.isfinite(x):
        return _jint(x)
    return _jint(math.floor(x))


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

#: All seventeen of `METHODS` whose arithmetic is transcribed here.
BUILT_METHODS = METHODS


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


def huang(data) -> int:
    """Huang, `:228-311` — Huang & Wang (1995) fuzzy entropy minimization, ported by
    G. Landini from M. Emre Celebi's FOURIER 0.8 routines.

        term = 1.0 / (double) (last_bin - first_bin);
        ...
        mu_x = 1.0 / (1.0 + term * Math.abs(ih - mu_0[it]));
        if (!((mu_x < 1e-06) || (mu_x > 0.999999))) {
            ent += data[ih] * (-mu_x * Math.log(mu_x) - (1.0 - mu_x) * Math.log(1.0 - mu_x));
        }
    """
    n = len(data)
    threshold = -1                                                   # :235
    first_bin = 0                                                    # :247
    for ih in range(n):                                              # :248-253
        if data[ih] != 0:
            first_bin = ih
            break
    last_bin = n - 1                                                 # :256
    for ih in range(n - 1, first_bin - 1, -1):                       # :257-262
        if data[ih] != 0:
            last_bin = ih
            break
    term = _jdiv(1.0, float(last_bin - first_bin))                   # :263
    mu_0 = [0.0] * n                                                 # :264
    sum_pix = num_pix = 0                                            # :265
    for ih in range(first_bin, n):                                   # :266-271
        sum_pix += ih * int(data[ih])
        num_pix += int(data[ih])
        mu_0[ih] = _jdiv(float(sum_pix), float(num_pix))
    mu_1 = [0.0] * n                                                 # :273
    sum_pix = num_pix = 0                                            # :274
    for ih in range(last_bin, 0, -1):                                # :275-280
        sum_pix += ih * int(data[ih])
        num_pix += int(data[ih])
        mu_1[ih - 1] = _jdiv(float(sum_pix), float(num_pix))
    threshold = -1                                                   # :283
    min_ent = _DOUBLE_MAX_VALUE                                      # :284
    # With a finite `term` and a non-`NaN` mean, `mu_x` is never `NaN`, so a bin with
    # `data[ih] == 0` only ever adds `0.0 * finite` (`ent` is never `-0.0`): the single ordered
    # accumulator below then visits just the non-empty bins, in the same order. Otherwise
    # (all-zero histogram, `first_bin == last_bin`) it walks every bin like Java does.
    nz = [ih for ih in range(n) if data[ih] != 0]
    cnt = [0] * n
    seen = 0
    for ih in range(n):
        if data[ih] != 0:
            seen += 1
        cnt[ih] = seen
    log = math.log
    for it in range(n):                                              # :285-309
        ent = 0.0                                                    # :286
        mu_a = mu_0[it]
        mu_b = mu_1[it]
        split = cnt[it]
        fast_a = term < _DOUBLE_MAX_VALUE and mu_a == mu_a
        fast_b = term < _DOUBLE_MAX_VALUE and mu_b == mu_b
        for ih in (nz[:split] if fast_a else range(it + 1)):         # :287-294
            den = 1.0 + term * abs(ih - mu_a)
            mu_x = 1.0 / den if den != 0.0 else _jdiv(1.0, den)      # :289
            if not (mu_x < 1e-06 or mu_x > 0.999999):                # :290
                ent += data[ih] * (
                    -mu_x * log(mu_x) - (1.0 - mu_x) * log(1.0 - mu_x)
                )                                                    # :292
        for ih in (nz[split:] if fast_b else range(it + 1, n)):      # :296-303
            den = 1.0 + term * abs(ih - mu_b)
            mu_x = 1.0 / den if den != 0.0 else _jdiv(1.0, den)      # :298
            if not (mu_x < 1e-06 or mu_x > 0.999999):                # :299
                ent += data[ih] * (
                    -mu_x * log(mu_x) - (1.0 - mu_x) * log(1.0 - mu_x)
                )                                                    # :301
        if ent < min_ent:                                            # :305-308
            min_ent = ent
            threshold = it
    return threshold                                                 # :310


def bimodal_test(y) -> bool:
    """bimodalTest, `:367-382` — true when `y` has **strictly** two strict local maxima.

        for (int k=1; k<len-1; k++) {
            if (y[k-1] < y[k] && y[k+1] < y[k]) {
                modes++;
                if (modes>2) return false;
            }
        }
        if (modes == 2) b = true;
        return b;
    """
    length = len(y)                                                  # :368
    b = False                                                        # :369
    modes = 0                                                        # :370
    for k in range(1, length - 1):                                   # :372-378
        if y[k - 1] < y[k] and y[k + 1] < y[k]:                      # :373
            modes += 1                                               # :374
            if modes > 2:                                            # :375-376
                return False
    if modes == 2:                                                   # :379-380
        b = True
    return b                                                         # :381


def intermodes(data) -> int:
    """Intermodes, `:384-432` — Prewitt & Mendelsohn (1966) midpoint between two smoothed
    modes, using an **in-place** 3-point running mean filter up to 10,000 iterations.

        while (!bimodalTest(iHisto)) {
            double previous = 0, current = 0, next = iHisto[0];
            for (int i = 0; i < data.length - 1; i++) {
                previous = current;
                current = next;
                next = iHisto[i + 1];
                iHisto[i] = (previous + current + next) / 3;
            }
            iHisto[data.length - 1] = (current + next) / 3;
            iter++;
            if (iter>10000) { ... return -1; }
        }
    """
    n = len(data)
    iter_count = 0                                                   # :399
    threshold = -1                                                   # :400
    if n < 2:
        i_histo = [float(v) for v in data]                           # :398, :401-402
        while not bimodal_test(i_histo):                             # :404
            previous = 0.0                                           # :406
            current = 0.0
            next_val = i_histo[0]
            for i in range(n - 1):                                   # :407-412
                previous = current                                   # :408
                current = next_val                                   # :409
                next_val = i_histo[i + 1]                            # :410
                i_histo[i] = (previous + current + next_val) / 3.0   # :411
            i_histo[n - 1] = (current + next_val) / 3.0              # :413
            iter_count += 1                                          # :414
            if iter_count > 10000:                                   # :415-419
                threshold = -1
                IJ.log("Intermodes Threshold not found after 10000 iterations.")
                return threshold
    else:
        # The Java loop carries the *old* neighbours in previous/current/next, so it is an
        # exact Jacobi 3-point mean; the vector form adds left-to-right like Java does.
        h = np.array([float(v) for v in data], dtype=np.float64)     # :398, :401-402
        t = np.empty(n, dtype=np.float64)
        while not (                                                  # :404 (bimodal_test)
            n > 2
            and int(np.count_nonzero((h[:-2] < h[1:-1]) & (h[2:] < h[1:-1]))) == 2
        ):
            if n > 2:                                                # :407-412
                t[1:-1] = ((h[:-2] + h[1:-1]) + h[2:]) / 3.0
            t[0] = (h[0] + h[1]) / 3.0                               # :411 (previous = 0)
            t[-1] = (h[-2] + h[-1]) / 3.0                            # :413
            h, t = t, h
            iter_count += 1                                          # :414
            if iter_count > 10000:                                   # :415-419
                threshold = -1
                IJ.log("Intermodes Threshold not found after 10000 iterations.")
                return threshold
        i_histo = h.tolist()
    tt = 0                                                           # :423
    for i in range(1, n - 1):                                        # :424-429
        if i_histo[i - 1] < i_histo[i] and i_histo[i + 1] < i_histo[i]:
            tt += i                                                  # :426
    threshold = _jfloor_int(tt / 2.0)                                # :430
    return threshold                                                 # :431


def iso_data(data) -> int:
    """IsoData, `:434-494` — Ridler & Calvard (1978) / NIH Image iterative intermeans.

        if (totl > 0 && toth > 0) {
            l /= totl;
            h /= toth;
            if (g == (int) Math.round((l + h) / 2.0))
                break;
        }

    **`l /= totl` and `h /= toth` are Java `int` divisions** (`:461` declares `int i, l,
    toth, totl, h, g=0`), and bin `g` itself is excluded from both sums (`i < g` and
    `i = g + 1`), which is why `AutoThresholder.java:460` notes *"There is a discrepancy
    with IJ because they are slightly different methods"*.
    """
    n = len(data)
    g = 0                                                            # :461
    for i in range(1, n):                                            # :462-467
        if data[i] > 0:                                              # :463
            g = i + 1                                                # :464
            break                                                    # :465
    while True:                                                      # :468
        low_sum = 0                                                  # :469
        totl = 0                                                     # :470
        for i in range(g):                                           # :471-474
            totl = totl + int(data[i])                               # :472
            low_sum = low_sum + (int(data[i]) * i)                   # :473
        high_sum = 0                                                 # :475
        toth = 0                                                     # :476
        for i in range(g + 1, n):                                    # :477-480
            toth += int(data[i])                                     # :478
            high_sum += int(data[i]) * i                             # :479
        if totl > 0 and toth > 0:                                    # :481
            low_sum = int(low_sum / totl)                            # :482 (Java int /=)
            high_sum = int(high_sum / toth)                          # :483 (Java int /=)
            if g == image_plus.java_round_to_int((low_sum + high_sum) / 2.0):  # :484
                break                                                # :485
        g += 1                                                       # :487
        if g > n - 2:                                                # :488-491
            IJ.log("IsoData Threshold not found.")
            return -1
    return g                                                         # :493


def li(data) -> int:
    """Li, `:496-576` — Li & Tam (1998) iterative minimum cross-entropy thresholding.

        temp = (mean_back - mean_obj) / (Math.log(mean_back) - Math.log(mean_obj));
        if (temp < -2.220446049250313E-16)
            new_thresh = (int) (temp - 0.5);
        else
            new_thresh = (int) (temp + 0.5);
    """
    n = len(data)
    tolerance = 0.5                                                  # :523
    num_pixels = 0                                                   # :524
    for ih in range(n):                                              # :525-526
        num_pixels += int(data[ih])
    mean_val = 0.0                                                   # :529
    for ih in range(n):                                              # :530-531
        mean_val += ih * int(data[ih])
    mean_val = _jdiv(mean_val, float(num_pixels))                    # :532
    new_thresh = mean_val                                            # :534
    while True:                                                      # :536, a do/while
        old_thresh = new_thresh                                      # :537
        threshold = _jint(old_thresh + 0.5)                          # :538
        sum_back = 0                                                 # :541
        num_back = 0                                                 # :542
        for ih in range(min(threshold + 1, n)):                      # :543-546
            sum_back += ih * int(data[ih])
            num_back += int(data[ih])
        mean_back = 0.0 if num_back == 0 else (sum_back / float(num_back))  # :547
        sum_obj = 0                                                  # :549
        num_obj = 0                                                  # :550
        for ih in range(max(0, threshold + 1), n):                   # :551-554
            sum_obj += ih * int(data[ih])
            num_obj += int(data[ih])
        mean_obj = 0.0 if num_obj == 0 else (sum_obj / float(num_obj))      # :555
        temp = _jdiv(
            mean_back - mean_obj,
            _jlog(mean_back) - _jlog(mean_obj),
        )                                                            # :565
        if temp < -_DBL_EPSILON:                                     # :567-568
            new_thresh = float(_jint(temp - 0.5))
        else:                                                        # :569-570
            new_thresh = float(_jint(temp + 0.5))
        if not (abs(new_thresh - old_thresh) > tolerance):           # :574
            break
    return threshold                                                 # :575


def max_entropy(data) -> int:
    """MaxEntropy, `:578-661` — Kapur, Sahoo & Wong (1985) maximum Shannon entropy.

        max_ent = Double.MIN_VALUE;
        for (it = first_bin; it <= last_bin; it++) {
            ...
            if (max_ent < tot_ent) { max_ent = tot_ent; threshold = it; }
        }
    """
    n = len(data)
    threshold = -1                                                   # :586
    norm_histo = [0.0] * n                                           # :594
    p1 = [0.0] * n                                                   # :595
    p2 = [0.0] * n                                                   # :596
    total = 0                                                        # :598
    for ih in range(n):                                              # :599-600
        total += int(data[ih])
    for ih in range(n):                                              # :602-603
        norm_histo[ih] = _jdiv(float(data[ih]), float(total))
    p1[0] = norm_histo[0]                                            # :605
    p2[0] = 1.0 - p1[0]                                              # :606
    for ih in range(1, n):                                           # :607-610
        p1[ih] = p1[ih - 1] + norm_histo[ih]
        p2[ih] = 1.0 - p1[ih]
    first_bin = 0                                                    # :613
    for ih in range(n):                                              # :614-619
        if not (abs(p1[ih]) < _DBL_EPSILON):
            first_bin = ih
            break
    last_bin = n - 1                                                 # :622
    for ih in range(n - 1, first_bin - 1, -1):                       # :623-628
        if not (abs(p2[ih]) < _DBL_EPSILON):
            last_bin = ih
            break
    max_ent = _DOUBLE_MIN_VALUE                                      # :632
    nz = [ih for ih in range(n) if data[ih] != 0]
    cnt = [0] * n
    seen = 0
    for ih in range(n):
        if data[ih] != 0:
            seen += 1
        cnt[ih] = seen
    log = math.log
    inf = math.inf
    for it in range(first_bin, last_bin + 1):                        # :634-659
        pb = p1[it]
        pc = p2[it]
        split = cnt[it]
        ent_back = 0.0                                               # :636
        for ih in nz[:split]:                                        # :637-641
            ratio = norm_histo[ih] / pb if pb != 0.0 else _jdiv(norm_histo[ih], pb)
            ent_back -= ratio * (log(ratio) if 0.0 < ratio < inf else _jlog(ratio))  # :639
        ent_obj = 0.0                                                # :644
        for ih in nz[split:]:                                        # :645-649
            ratio = norm_histo[ih] / pc if pc != 0.0 else _jdiv(norm_histo[ih], pc)
            ent_obj -= ratio * (log(ratio) if 0.0 < ratio < inf else _jlog(ratio))  # :647
        tot_ent = ent_back + ent_obj                                 # :652
        if max_ent < tot_ent:                                        # :655-658
            max_ent = tot_ent
            threshold = it
    return threshold                                                 # :660


def mean(data) -> int:
    """Mean, `:663-676` — Glasbey (1993) mean of the greyscale data.

        long tot=0, sum=0;
        for (int i=0; i<data.length; i++) {
            tot += data[i];
            sum += ((long)i * (long)data[i]);
        }
        threshold = (int) Math.floor(sum/tot);

    `sum/tot` at `:674` is **Java `long` integer division** before `Math.floor` sees it.
    """
    tot = 0                                                          # :669
    total_sum = 0
    for i in range(len(data)):                                       # :670-673
        tot += int(data[i])
        total_sum += i * int(data[i])
    if tot == 0:
        return 0
    return int(total_sum / tot)                                      # :674-675


def _min_error_a(y, j: int) -> float:
    """A, `:726-731` — cumulative count up to bin `j`."""
    if j >= len(y):
        j = len(y) - 1
    x = 0.0                                                          # :727
    for i in range(j + 1):                                           # :728-729
        x += float(y[i])
    return x                                                         # :730


def _min_error_b(y, j: int) -> float:
    """B, `:733-738` — cumulative first moment up to bin `j`."""
    if j >= len(y):
        j = len(y) - 1
    x = 0.0                                                          # :734
    for i in range(j + 1):                                           # :735-736
        x += float(i * int(y[i]))
    return x                                                         # :737


def _min_error_c(y, j: int) -> float:
    """C, `:740-745` — cumulative second moment up to bin `j`."""
    if j >= len(y):
        j = len(y) - 1
    x = 0.0                                                          # :741
    for i in range(j + 1):                                           # :742-743
        x += float(i * i * int(y[i]))
    return x                                                         # :744


def min_error_i(data) -> int:
    """MinErrorI, `:678-724` — Kittler & Illingworth (1986) minimum error thresholding,
    ported by G. Landini from Antti Niemisto's HistThresh toolbox.

        int threshold = Mean(data);
        int Tprev = -2;
        while (threshold != Tprev) {
            ...
            sqterm = (w1*w1) - w0*w2;
            if (sqterm < 0) { IJ.log("MinError(I): not converging"); return threshold; }
            Tprev = threshold;
            temp = (w1 + Math.sqrt(sqterm)) / w0;
            if (Double.isNaN(temp)) {
                IJ.log("MinError(I): NaN, not converging");
                threshold = Tprev;
            } else
                threshold = (int) Math.floor(temp);
        }
    """
    n = len(data)
    threshold = mean(data)                                           # :686
    t_prev = -2                                                      # :687
    while threshold != t_prev:                                       # :690
        a_t = _min_error_a(data, threshold)
        a_end = _min_error_a(data, n - 1)
        b_t = _min_error_b(data, threshold)
        b_end = _min_error_b(data, n - 1)
        c_t = _min_error_c(data, threshold)
        c_end = _min_error_c(data, n - 1)

        mu = _jdiv(b_t, a_t)                                         # :692
        nu = _jdiv(b_end - b_t, a_end - a_t)                         # :693
        p = _jdiv(a_t, a_end)                                        # :694
        q = _jdiv(a_end - a_t, a_end)                                # :695
        sigma2 = _jdiv(c_t, a_t) - (mu * mu)                         # :696
        tau2 = _jdiv(c_end - c_t, a_end - a_t) - (nu * nu)           # :697

        w0 = _jdiv(1.0, sigma2) - _jdiv(1.0, tau2)                   # :700
        w1 = _jdiv(mu, sigma2) - _jdiv(nu, tau2)                     # :701
        w2 = (
            _jdiv(mu * mu, sigma2)
            - _jdiv(nu * nu, tau2)
            + _jlog10(_jdiv(sigma2 * (q * q), tau2 * (p * p)))
        )                                                            # :702

        sqterm = (w1 * w1) - w0 * w2                                 # :705
        if sqterm < 0:                                               # :706-709
            IJ.log("MinError(I): not converging")
            return threshold

        t_prev = threshold                                           # :712
        temp = _jdiv(w1 + _jsqrt(sqterm), w0)                        # :713

        if math.isnan(temp):                                         # :715-718
            IJ.log("MinError(I): NaN, not converging")
            threshold = t_prev
        else:                                                        # :719-720
            threshold = _jfloor_int(temp)
    return threshold                                                 # :723


def minimum(data) -> int:
    """Minimum, `:747-796` — Prewitt & Mendelsohn (1966) valley minimum between two smoothed
    modes, using an out-of-place 3-point running mean filter (`tHisto`) up to 10,000
    iterations.

        while (!bimodalTest(iHisto)) {
            for (int i=1; i<data.length - 1; i++)
                tHisto[i] = (iHisto[i-1] + iHisto[i] + iHisto[i+1])/3;
            tHisto[0] = (iHisto[0]+iHisto[1])/3;
            tHisto[data.length - 1] = (iHisto[data.length - 2]+iHisto[data.length - 1])/3;
            System.arraycopy(tHisto, 0, iHisto, 0, iHisto.length);
            iter++;
            if (iter>10000) { ... return -1; }
        }
    """
    n = len(data)
    if n < 2:                                                        # :748-749
        return 0
    iter_count = 0                                                   # :762
    threshold = -1                                                   # :763
    max_bin = -1                                                     # :764
    h = np.empty(n, dtype=np.float64)                                # :765
    for i in range(n):                                               # :767-770
        h[i] = float(data[i])
        if data[i] > 0:
            max_bin = i
    t = np.empty(n, dtype=np.float64)                                # :771
    while not (                                                      # :772 (bimodal_test)
        n > 2 and int(np.count_nonzero((h[:-2] < h[1:-1]) & (h[2:] < h[1:-1]))) == 2
    ):
        if n > 2:                                                    # :774-775
            t[1:-1] = ((h[:-2] + h[1:-1]) + h[2:]) / 3.0
        t[0] = (h[0] + h[1]) / 3.0                                   # :776
        t[-1] = (h[-2] + h[-1]) / 3.0                                # :777
        h, t = t, h                                                  # :778
        iter_count += 1                                              # :779
        if iter_count > 10000:                                       # :780-784
            threshold = -1
            IJ.log("Minimum Threshold not found after 10000 iterations.")
            return threshold
    i_histo = h.tolist()
    for i in range(1, max_bin):                                      # :788-794
        if i_histo[i - 1] > i_histo[i] and i_histo[i + 1] >= i_histo[i]:  # :790
            threshold = i                                            # :791
            break                                                    # :792
    return threshold                                                 # :795


def moments(data) -> int:
    """Moments, `:798-848` — Tsai (1985) moment-preserving thresholding.

        cd = m0 * m2 - m1 * m1;
        c0 = (-m2 * m2 + m1 * m3) / cd;
        c1 = (m0 * -m3 + m2 * m1) / cd;
        z0 = 0.5 * (-c1 - Math.sqrt(c1 * c1 - 4.0 * c0));
        z1 = 0.5 * (-c1 + Math.sqrt(c1 * c1 - 4.0 * c0));
        p0 = (z1 - m1) / (z1 - z0);
    """
    n = len(data)
    total = 0.0                                                      # :806
    m0 = 1.0                                                         # :807
    m1 = 0.0
    m2 = 0.0
    m3 = 0.0
    threshold = -1                                                   # :809
    histo = [0.0] * n                                                # :811
    for i in range(n):                                               # :813-814
        total += float(data[i])
    for i in range(n):                                               # :816-817
        histo[i] = _jdiv(float(data[i]), total)
    for i in range(n):                                               # :820-824
        m1 += i * histo[i]                                           # :821
        # Java multiplies the indices as signed ints before weighting by a double.
        m2 += int32(i * i) * histo[i]                                # :822
        m3 += int32(i * i * i) * histo[i]                            # :823
    cd = m0 * m2 - m1 * m1                                           # :830
    c0 = _jdiv(-m2 * m2 + m1 * m3, cd)                               # :831
    c1 = _jdiv(m0 * -m3 + m2 * m1, cd)                               # :832
    z0 = 0.5 * (-c1 - _jsqrt(c1 * c1 - 4.0 * c0))                    # :833
    z1 = 0.5 * (-c1 + _jsqrt(c1 * c1 - 4.0 * c0))                    # :834
    p0 = _jdiv(z1 - m1, z1 - z0)                                     # :835
    cum_sum = 0.0                                                    # :839
    for i in range(n):                                               # :840-846
        cum_sum += histo[i]                                          # :841
        if cum_sum > p0:                                             # :842
            threshold = i                                            # :843
            break                                                    # :844
    return threshold                                                 # :847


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
    mean_arr = [0.0] * n                                             # :862
    histo = [0.0] * n                                                # :863
    for ih in range(n):                                              # :866-867
        num_pixels = num_pixels + int(data[ih])
    term = 1.0 / float(num_pixels) if num_pixels != 0 else float("inf")  # :869
    for ih in range(n):                                              # :872-874
        histo[ih] = term * float(data[ih])
    cnh[0] = histo[0]                                                # :877
    for ih in range(1, n):                                           # :878-880
        cnh[ih] = cnh[ih - 1] + histo[ih]
    mean_arr[0] = 0.0                                                # :882
    for ih in range(1, n):                                           # :884-886
        mean_arr[ih] = mean_arr[ih - 1] + float(ih) * histo[ih]
    total_mean = mean_arr[n - 1]                                     # :888
    threshold = -2147483648                                          # :891, Integer.MIN_VALUE
    max_bcv = 0.0                                                    # :892
    for ih in range(n):                                              # :894-902
        bcv = total_mean * cnh[ih] - mean_arr[ih]                    # :895
        denom = cnh[ih] * (1.0 - cnh[ih])                            # :896
        quot = _jdiv(bcv, denom)
        bcv *= quot
        if max_bcv < bcv:                                            # :898-901
            max_bcv = bcv
            threshold = ih
    return threshold                                                 # :903


def partial_sum(y, j: int) -> float:
    """partialSum, `:936-941` — cumulative sum of `y[0..j]` as `double`."""
    x = 0.0                                                          # :937
    for i in range(j + 1):                                           # :938-939
        x += float(y[i])
    return x                                                         # :940


def percentile(data) -> int:
    """Percentile, `:906-933` — Doyle (1962) 0.5-fractile threshold.

        double total = partialSum(data, data.length - 1);
        double temp = 1.0;
        for (int i=0; i<data.length; i++) {
            avec[i] = Math.abs((partialSum(data, i)/total) - ptile);
            if (avec[i] < temp) { temp = avec[i]; threshold = i; }
        }
    """
    n = len(data)
    _iter = 0                                                        # :914
    threshold = -1                                                   # :915
    ptile = 0.5                                                      # :916
    avec = [0.0] * n                                                 # :917-920
    total = partial_sum(data, n - 1)                                 # :922
    temp = 1.0                                                       # :923
    running = 0.0
    for i in range(n):                                               # :924-931
        running += float(data[i])
        avec[i] = abs(_jdiv(running, total) - ptile)                 # :925
        if avec[i] < temp:                                           # :927-930
            temp = avec[i]
            threshold = i
    return threshold                                                 # :932


def renyi_entropy(data) -> int:
    """RenyiEntropy, `:944-1142` — Kapur, Sahoo & Wong (1985) Renyi entropy thresholding
    combining `alpha = 1.0` (`t_star2`), `alpha = 0.5` (`t_star1`), and `alpha = 2.0`
    (`t_star3`) with sorted order-statistic weights `(beta1, beta2, beta3)`.
    """
    n = len(data)
    norm_histo = [0.0] * n                                           # :968
    p1 = [0.0] * n                                                   # :969
    p2 = [0.0] * n                                                   # :970
    total = 0                                                        # :972
    for ih in range(n):                                              # :973-974
        total += int(data[ih])
    for ih in range(n):                                              # :976-977
        norm_histo[ih] = _jdiv(float(data[ih]), float(total))
    p1[0] = norm_histo[0]                                            # :979
    p2[0] = 1.0 - p1[0]                                              # :980
    for ih in range(1, n):                                           # :981-984
        p1[ih] = p1[ih - 1] + norm_histo[ih]
        p2[ih] = 1.0 - p1[ih]
    first_bin = 0                                                    # :987
    for ih in range(n):                                              # :988-993
        if not (abs(p1[ih]) < _DBL_EPSILON):
            first_bin = ih
            break
    last_bin = n - 1                                                 # :996
    for ih in range(n - 1, first_bin - 1, -1):                       # :997-1002
        if not (abs(p2[ih]) < _DBL_EPSILON):
            last_bin = ih
            break

    # Maximum Entropy Thresholding (alpha = 1.0), :1004-1039
    threshold = 0                                                    # :1009
    max_ent = 0.0                                                    # :1010
    # Bins with `data[ih] == 0` are skipped by the Java guard in the alpha = 1.0 loop; in the
    # other two loops they add exactly `0.0` whenever the divisor is a nonzero number and
    # `total != 0` (then `norm_histo[ih]` is a true zero), so those loops skip them too.
    nz = [ih for ih in range(n) if data[ih] != 0]
    cnt = [0] * n
    seen = 0
    for ih in range(n):
        if data[ih] != 0:
            seen += 1
        cnt[ih] = seen
    log = math.log
    sqrt = math.sqrt
    inf = math.inf
    nan = math.nan
    for it in range(first_bin, last_bin + 1):                        # :1012-1038
        pb = p1[it]
        pc = p2[it]
        split = cnt[it]
        ent_back = 0.0                                               # :1014
        for ih in nz[:split]:                                        # :1015-1019
            ratio = norm_histo[ih] / pb if pb != 0.0 else _jdiv(norm_histo[ih], pb)
            ent_back -= ratio * (log(ratio) if 0.0 < ratio < inf else _jlog(ratio))
        ent_obj = 0.0                                                # :1022
        for ih in nz[split:]:                                        # :1023-1027
            ratio = norm_histo[ih] / pc if pc != 0.0 else _jdiv(norm_histo[ih], pc)
            ent_obj -= ratio * (log(ratio) if 0.0 < ratio < inf else _jlog(ratio))
        tot_ent = ent_back + ent_obj                                 # :1030
        if max_ent < tot_ent:                                        # :1034-1037
            max_ent = tot_ent
            threshold = it
    t_star2 = threshold                                              # :1039

    # alpha = 0.5, :1042-1066
    threshold = 0                                                    # :1042
    max_ent = 0.0                                                    # :1043
    alpha = 0.5                                                      # :1044
    term = 1.0 / (1.0 - alpha)                                       # :1045
    for it in range(first_bin, last_bin + 1):                        # :1046-1064
        pb = p1[it]
        pc = p2[it]
        split = cnt[it]
        sparse_b = total != 0 and pb == pb and pb != 0.0
        sparse_c = total != 0 and pc == pc and pc != 0.0
        ent_back = 0.0                                               # :1048
        for ih in (nz[:split] if sparse_b else range(it + 1)):       # :1049-1050
            ratio = norm_histo[ih] / pb if pb != 0.0 else _jdiv(norm_histo[ih], pb)
            ent_back += sqrt(ratio) if ratio >= 0.0 else nan
        ent_obj = 0.0                                                # :1053
        for ih in (nz[split:] if sparse_c else range(it + 1, n)):    # :1054-1055
            ratio = norm_histo[ih] / pc if pc != 0.0 else _jdiv(norm_histo[ih], pc)
            ent_obj += sqrt(ratio) if ratio >= 0.0 else nan
        prod = ent_back * ent_obj
        tot_ent = term * (_jlog(prod) if prod > 0.0 else 0.0)        # :1058
        if tot_ent > max_ent:                                        # :1060-1063
            max_ent = tot_ent
            threshold = it
    t_star1 = threshold                                              # :1066

    # alpha = 2.0, :1068-1092
    threshold = 0                                                    # :1068
    max_ent = 0.0                                                    # :1069
    alpha = 2.0                                                      # :1070
    term = 1.0 / (1.0 - alpha)                                       # :1071
    for it in range(first_bin, last_bin + 1):                        # :1072-1090
        ent_back = 0.0                                               # :1074
        p1_sq = p1[it] * p1[it]
        split = cnt[it]
        sparse_b = total != 0 and p1_sq == p1_sq and p1_sq != 0.0
        for ih in (nz[:split] if sparse_b else range(it + 1)):       # :1075-1076
            sq = norm_histo[ih] * norm_histo[ih]
            ent_back += sq / p1_sq if p1_sq != 0.0 else _jdiv(sq, p1_sq)
        ent_obj = 0.0                                                # :1079
        p2_sq = p2[it] * p2[it]
        sparse_c = total != 0 and p2_sq == p2_sq and p2_sq != 0.0
        for ih in (nz[split:] if sparse_c else range(it + 1, n)):    # :1080-1081
            sq = norm_histo[ih] * norm_histo[ih]
            ent_obj += sq / p2_sq if p2_sq != 0.0 else _jdiv(sq, p2_sq)
        prod = ent_back * ent_obj
        tot_ent = term * (_jlog(prod) if prod > 0.0 else 0.0)        # :1084
        if tot_ent > max_ent:                                        # :1086-1089
            max_ent = tot_ent
            threshold = it
    t_star3 = threshold                                              # :1092

    # Sort t_star1, t_star2, t_star3, :1094-1109
    if t_star2 < t_star1:                                            # :1095-1099
        t_star1, t_star2 = t_star2, t_star1
    if t_star3 < t_star2:                                            # :1100-1104
        t_star2, t_star3 = t_star3, t_star2
    if t_star2 < t_star1:                                            # :1105-1109
        t_star1, t_star2 = t_star2, t_star1

    # Adjust beta values, :1111-1135
    if abs(t_star1 - t_star2) <= 5:                                  # :1112
        if abs(t_star2 - t_star3) <= 5:                              # :1113-1117
            beta1, beta2, beta3 = 1, 2, 1
        else:                                                        # :1118-1122
            beta1, beta2, beta3 = 0, 1, 3
    else:                                                            # :1124
        if abs(t_star2 - t_star3) <= 5:                              # :1125-1129
            beta1, beta2, beta3 = 3, 1, 0
        else:                                                        # :1130-1134
            beta1, beta2, beta3 = 1, 2, 1

    omega = p1[t_star3] - p1[t_star1]                                # :1138
    opt_threshold = _jint(
        t_star1 * (p1[t_star1] + 0.25 * omega * beta1)
        + 0.25 * t_star2 * omega * beta2
        + t_star3 * (p2[t_star3] + 0.25 * omega * beta3)
    )                                                                # :1139
    return opt_threshold                                             # :1141


def shanbhag(data) -> int:
    """Shanbhag, `:1145-1225` — Shanbhag (1994) fuzzy information measure thresholding.

        term = 0.5 / P1[it];
        for (ih = 1; ih <= it; ih++)
            ent_back -= norm_histo[ih] * Math.log(1.0 - term * P1[ih - 1]);
        ent_back *= term;
    """
    n = len(data)
    norm_histo = [0.0] * n                                           # :1158
    p1 = [0.0] * n                                                   # :1159
    p2 = [0.0] * n                                                   # :1160
    total = 0                                                        # :1162
    for ih in range(n):                                              # :1163-1164
        total += int(data[ih])
    for ih in range(n):                                              # :1166-1167
        norm_histo[ih] = _jdiv(float(data[ih]), float(total))
    p1[0] = norm_histo[0]                                            # :1169
    p2[0] = 1.0 - p1[0]                                              # :1170
    for ih in range(1, n):                                           # :1171-1174
        p1[ih] = p1[ih - 1] + norm_histo[ih]
        p2[ih] = 1.0 - p1[ih]
    first_bin = 0                                                    # :1177
    for ih in range(n):                                              # :1178-1183
        if not (abs(p1[ih]) < _DBL_EPSILON):
            first_bin = ih
            break
    last_bin = n - 1                                                 # :1186
    for ih in range(n - 1, first_bin - 1, -1):                       # :1187-1192
        if not (abs(p2[ih]) < _DBL_EPSILON):
            last_bin = ih
            break
    threshold = -1                                                   # :1196
    min_ent = _DOUBLE_MAX_VALUE                                      # :1197
    for it in range(first_bin, last_bin + 1):                        # :1199-1223
        ent_back = 0.0                                               # :1201
        term = _jdiv(0.5, p1[it])                                    # :1202
        for ih in range(1, it + 1):                                  # :1203-1205
            ent_back -= norm_histo[ih] * _jlog(1.0 - term * p1[ih - 1])
        ent_back *= term                                             # :1206
        ent_obj = 0.0                                                # :1209
        term = _jdiv(0.5, p2[it])                                    # :1210
        for ih in range(it + 1, n):                                  # :1211-1213
            ent_obj -= norm_histo[ih] * _jlog(1.0 - term * p2[ih])
        ent_obj *= term                                              # :1214
        tot_ent = abs(ent_back - ent_obj)                            # :1217
        if tot_ent < min_ent:                                        # :1219-1222
            min_ent = tot_ent
            threshold = it
    return threshold                                                 # :1224


def triangle(data) -> int:
    """Triangle, `:1228-1328` — Zack, Rogers & Latt (1977) triangle chord distance, with
    G. Landini's bidirectional skew check (reversing `data` in place when the right tail is
    longer than the left, and reversing it back before returning).
    """
    n = len(data)
    min_bin = 0                                                      # :1236
    dmax = 0
    max_bin = 0
    min2 = 0
    for i in range(n):                                               # :1237-1242
        if data[i] > 0:
            min_bin = i
            break
    if min_bin > 0:                                                  # :1243
        min_bin -= 1
    for i in range(n - 1, 0, -1):                                    # :1250-1255
        if data[i] > 0:
            min2 = i
            break
    if min2 < n - 1:                                                 # :1256
        min2 += 1
    for i in range(n):                                               # :1258-1263
        if data[i] > dmax:
            max_bin = i
            dmax = int(data[i])
    inverted = False                                                 # :1266
    if (max_bin - min_bin) < (min2 - max_bin):                       # :1267-1284
        inverted = True                                              # :1270
        left = 0                                                     # :1271
        right = n - 1                                                # :1272
        while left < right:                                          # :1273-1281
            temp = data[left]
            data[left] = data[right]
            data[right] = temp
            left += 1
            right -= 1
        min_bin = n - 1 - min2                                       # :1282
        max_bin = n - 1 - max_bin                                    # :1283
    if min_bin == max_bin:                                           # :1286-1289
        return min_bin
    nx = float(data[max_bin])                                        # :1294
    ny = float(min_bin - max_bin)                                    # :1295
    d = math.sqrt(nx * nx + ny * ny)                                 # :1296
    nx = _jdiv(nx, d)                                                # :1297
    ny = _jdiv(ny, d)                                                # :1298
    d = nx * min_bin + ny * data[min_bin]                            # :1299
    split = min_bin                                                  # :1302
    split_distance = 0.0                                             # :1303
    for i in range(min_bin + 1, max_bin + 1):                        # :1304-1310
        new_distance = nx * i + ny * data[i] - d                     # :1305
        if new_distance > split_distance:                            # :1306-1309
            split = i
            split_distance = new_distance
    split -= 1                                                       # :1311
    if inverted:                                                     # :1313-1325
        left = 0                                                     # :1315
        right = n - 1                                                # :1316
        while left < right:                                          # :1317-1323
            temp = data[left]
            data[left] = data[right]
            data[right] = temp
            left += 1
            right -= 1
        return n - 1 - split                                         # :1324
    return split                                                     # :1327


def yen(data) -> int:
    """Yen, `:1331-1383` — Yen, Chang & Chang (1995) maximum correlation criterion.

        crit = -1.0 * ((P1_sq[it] * P2_sq[it]) > 0.0 ? Math.log(P1_sq[it] * P2_sq[it]) : 0.0)
               + 2 * ((P1[it] * (1.0 - P1[it])) > 0.0 ? Math.log(P1[it] * (1.0 - P1[it])) : 0.0);
    """
    n = len(data)
    norm_histo = [0.0] * n                                           # :1348
    p1 = [0.0] * n                                                   # :1349
    p1_sq = [0.0] * n                                                # :1350
    p2_sq = [0.0] * n                                                # :1351
    total = 0                                                        # :1353
    for ih in range(n):                                              # :1354-1355
        total += int(data[ih])
    for ih in range(n):                                              # :1357-1358
        norm_histo[ih] = _jdiv(float(data[ih]), float(total))
    p1[0] = norm_histo[0]                                            # :1360
    for ih in range(1, n):                                           # :1361-1362
        p1[ih] = p1[ih - 1] + norm_histo[ih]
    p1_sq[0] = norm_histo[0] * norm_histo[0]                         # :1364
    for ih in range(1, n):                                           # :1365-1366
        p1_sq[ih] = p1_sq[ih - 1] + norm_histo[ih] * norm_histo[ih]
    p2_sq[n - 1] = 0.0                                               # :1368
    for ih in range(n - 2, -1, -1):                                  # :1369-1370
        p2_sq[ih] = p2_sq[ih + 1] + norm_histo[ih + 1] * norm_histo[ih + 1]
    threshold = -1                                                   # :1373
    max_crit = _DOUBLE_MIN_VALUE                                     # :1374
    for it in range(n):                                              # :1375-1381
        prod1 = p1_sq[it] * p2_sq[it]
        prod2 = p1[it] * (1.0 - p1[it])
        crit = (
            -1.0 * (_jlog(prod1) if prod1 > 0.0 else 0.0)
            + 2.0 * (_jlog(prod2) if prod2 > 0.0 else 0.0)
        )                                                            # :1376
        if crit > max_crit:                                          # :1377-1380
            max_crit = crit
            threshold = it
    return threshold                                                 # :1382


_DISPATCH = {
    "Default": default_iso_data,         # :65
    "IJ_IsoData": ij_iso_data,           # :66
    "Huang": huang,                      # :67
    "Intermodes": intermodes,            # :68
    "IsoData": iso_data,                 # :69
    "Li": li,                            # :70
    "MaxEntropy": max_entropy,           # :71
    "Mean": mean,                        # :72
    "MinError": min_error_i,             # :73
    "Minimum": minimum,                  # :74
    "Moments": moments,                  # :75
    "Otsu": otsu,                        # :76
    "Percentile": percentile,            # :77
    "RenyiEntropy": renyi_entropy,       # :78
    "Shanbhag": shanbhag,                # :79
    "Triangle": triangle,                # :80
    "Yen": yen,                          # :81
}


def get_threshold(method: str, histogram, subtract_one: bool = BILEVEL_SUBTRACT_ONE) -> int:
    """getThreshold, `:43-97` — the dispatch across all seventeen `AutoThresholder.Method`
    algorithms.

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

    `getThreshold(String, int[])` (`:90-97`) strips any suffix from the first space onward
    before calling `Method.valueOf`, so `"Otsu dark"` resolves to `Method.Otsu` while an
    unknown method name raises `ValueError`.

    `subtract_one` is `setBilevelSubractOne`'s argument (`:1385`), which
    `ImageProcessor.setAutoThreshold` sets from `addOne` immediately before this call
    (`ImageProcessor.java:648`). ij1 keeps it on the thresholder object; see
    `BILEVEL_SUBTRACT_ONE`.
    """
    if histogram is None:                                            # :44-45
        raise ValueError("Histogram is null")
    if not isinstance(method, str):
        raise ValueError(f"Invalid method ({method!r})")
    m_string = method
    space_idx = m_string.find(" ")                                   # :92-94
    if space_idx != -1:
        m_string = m_string[:space_idx]
    fn = _DISPATCH.get(m_string)                                     # :95
    if fn is None:
        raise ValueError(f"Invalid method (\"{method}\")")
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

    threshold = fn(histogram2)                                       # :64-82
    if threshold == -1:                                              # :83-84
        threshold = 0
    return threshold + min_bin                                       # :85
