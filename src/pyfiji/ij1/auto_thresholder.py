"""TRANSCRIPTION — ij/process/AutoThresholder.java, its **method names** and nothing else.

The class is seventeen histogram algorithms behind one dispatch (`getThreshold(Method, int[])`,
`:41-91`). What [#154](https://github.com/aseeber/PyFiji/issues/154) needs is the *list of their
names*, because `Thresholder` publishes it as a static and then draws it in a dialog:

    public static final String[] methods = AutoThresholder.getMethods();   // Thresholder.java:17
    gd.addChoice("Method:", methods, method);                              // Thresholder.java:74

So the seventeen strings are user-visible surface — a drop-down a click reads — while the
seventeen algorithms behind them are reached only through `setAutoThreshold`, which every
`Thresholder` arm that calls it is refused (`thresholder`'s `convert_stack_to_binary`,
`auto_threshold` and `update_threshold`). **That asymmetry is the module**: the names are
transcribed, `get_threshold` refuses, and the split is exactly where the evidence stops.

`Default` and `IJ_IsoData` are two of the seventeen and are *not* the same algorithm —
`getThreshold` maps `Default` to `IJDefault` (`:47`) and `IJ_IsoData` to `ij.process`'s own
`ImageProcessor.getAutoThreshold`. Naming both matters here because `Thresholder`'s dialog
defaults to `methods[0]`, which is `Default`, and its own `convertStackToBinary` then tests
`method.equals("Default")` to pick `ISODATA2` instead (`Thresholder.java:362-365`) — a third
spelling of nearly the same idea, in the one class that reads two of them.
"""
from __future__ import annotations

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


def get_threshold(method: str, histogram):
    """getThreshold, `:41-91` — **refused**, and the whole of the class's arithmetic with it.

    Seventeen algorithms, one per name in `METHODS`, each its own method of 30 to 90 lines
    over a 256-bin histogram. Nothing in PyFiji reaches them: every `Thresholder` arm that
    calls `setAutoThreshold` is itself refused, and the reference's two specimens both arrive
    with a threshold already set — `applyThreshold:163`'s `autoThreshold` is false on both,
    which is what makes the six cells transcribable without any of this.

    Named as a function rather than left out so that a citation into `AutoThresholder` lands
    somewhere true, and so that the mechanism a threshold row waits on has one address.
    """
    raise NotTranscribed(
        f"AutoThresholder.getThreshold({method!r}) (:41-91) — the seventeen histogram "
        f"algorithms behind AutoThresholder.Method. Reached only through "
        f"ImageProcessor.setAutoThreshold, which no built PyFiji row calls: the map's "
        f"threshold-layer mechanism is where these are owed. "
        f"len(histogram)={0 if histogram is None else len(histogram)}")
