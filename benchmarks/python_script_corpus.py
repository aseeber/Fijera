"""NOT A TRANSCRIPTION — 50-script Fiji Jython/Python compatibility corpus & benchmark.

Runs 50 self-contained, realistic Fiji-style Python scripts through
``Macro_Runner().run_python(code, arg)`` in-process, display-free, against
deterministically generated synthetic images in temporary directories. No binary
fixtures, no network, no ``PySide6`` import, no user prefs and no Fiji.app access.

Each script returns its postconditions as a ``result`` string of ``key=value``
tokens (``Macro_Runner.run_python`` returns ``str(result)``); the paired check
asserts exact numeric / pixel / table values. Wall-clock ms and peak
``tracemalloc`` KB are recorded per script.

CLI usage::

    python benchmarks/python_script_corpus.py
    python benchmarks/python_script_corpus.py --filter processor
    python benchmarks/python_script_corpus.py --out results.json
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import pathlib
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable

#: Snapshot before this module imports any `pyfiji` helper so module-level Qt imports
#: would be caught, while Qt imports made by unrelated tests before or between corpus
#: runs do not taint `display_free()`.
_PYSIDE6_BEFORE_IMPORT = "PySide6" in sys.modules
_PYSIDE6_IMPORTED_BY_CORPUS = False

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pyfiji.bench_core import (
    ensure_headless_pyfiji,
    isolated_pyfiji_runtime,
    parse_kv_result,
    reset_pyfiji_state,
)

#: The corpus' own name for the shared parser. Fifty checks and
#: `tests/test_python_script_corpus.py` call it `parse_result`; the canonical name
#: says which of two grammars it is, which only matters once both live together.
parse_result = parse_kv_result


def _f(m: dict[str, str], key: str) -> float:
    if key not in m:
        raise KeyError(f"missing key {key!r} (got {sorted(m)})")
    return float(m[key])


def _i(m: dict[str, str], key: str) -> int:
    return round(_f(m, key))


def _near(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


@dataclasses.dataclass(frozen=True)
class ScriptSpec:
    id: str
    category: str
    title: str
    code: str
    arg: str
    check: Callable[[dict[str, str]], tuple[bool, str]]


@dataclasses.dataclass
class ScriptRunResult:
    script_id: str
    category: str
    title: str
    passed: bool
    detail: str
    wall_ms: float
    peak_kb: float | None
    values: dict[str, str]
    error: str | None = None


# ===================================================================== shared script preamble

#: Prelude every script gets: Fiji scripts import from ``ij.*``, never from ``pyfiji.*``.
PRELUDE = """
import os
from ij import IJ, ImagePlus, ImageStack, Prefs, WindowManager
WORK = getArgument().split(';')[0]
"""


def _script(body: str) -> str:
    return PRELUDE + body


# ===================================================================== 1. core & IJ.run pipelines

CAT1 = "Core & IJ.run Pipelines"

_S01 = _script("""
imp = IJ.createImage("blank", "8-bit black", 64, 64, 1)
ip = imp.getProcessor()
ip.setColor(255)
ip.fillRect(0, 0, 10, 10)
st = imp.getStatistics()
result = "w=%d h=%d depth=%d sum=%d mean=%.6f" % (
    imp.getWidth(), imp.getHeight(), imp.getBitDepth(),
    int(round(st.mean * 64 * 64)), st.mean)
""")


def _c01(m):
    ok = (_i(m, "w") == 64 and _i(m, "h") == 64 and _i(m, "depth") == 8
          and _i(m, "sum") == 25500 and _near(_f(m, "mean"), 25500 / 4096.0, 1e-6))
    return ok, f"64x64 8-bit, 100 px of 255 -> sum 25500, mean 6.225586 (got {m})"


_S02 = _script("""
imp = IJ.createImage("disc", "8-bit black", 32, 32, 1)
ip = imp.getProcessor()
ip.setColor(200)
ip.fillRect(4, 4, 8, 8)
path = os.path.join(WORK, "roundtrip.tif")
IJ.saveAsTiff(imp, path)
re_imp = IJ.openImage(path)
a = imp.getProcessor().toNumpy()
b = re_imp.getProcessor().toNumpy()
result = "exists=%d w=%d h=%d identical=%d sum=%d" % (
    int(os.path.exists(path)), re_imp.getWidth(), re_imp.getHeight(),
    int((a == b).all()), int(b.sum()))
""")


def _c02(m):
    ok = (_i(m, "exists") == 1 and _i(m, "w") == 32 and _i(m, "h") == 32
          and _i(m, "identical") == 1 and _i(m, "sum") == 64 * 200)
    return ok, f"TIFF roundtrip is pixel-identical, sum 12800 (got {m})"


_S03 = _script("""
imp = IJ.createImage("delta", "32-bit black", 48, 48, 1)
ip = imp.getProcessor()
ip.putPixelValue(24, 24, 1000.0)
before = float(ip.toNumpy().sum())
IJ.run(imp, "Gaussian Blur...", "sigma=2")
arr = imp.getProcessor().toNumpy()
result = "before=%.4f after=%.4f peak=%.4f argmax=%d" % (
    before, float(arr.sum()), float(arr.max()),
    int(arr.argmax()))
""")


def _c03(m):
    ok = (_near(_f(m, "before"), 1000.0, 1e-6)
          and _near(_f(m, "after"), 1000.0, 1.0)
          and _i(m, "argmax") == 24 * 48 + 24
          and _f(m, "peak") < 1000.0)
    return ok, f"Gaussian blur conserves the 1000 sum and keeps the peak at (24,24) (got {m})"


_S04 = _script("""
import numpy as np
yy, xx = np.mgrid[0:64, 0:64]
arr = (20 + 0.8 * xx).astype(np.uint8)
arr[30:34, 30:34] = 200
imp = ImagePlus("ramp", arr)
IJ.run(imp, "Subtract Background...", "rolling=20")
out = imp.getProcessor().toNumpy()
result = "corner=%d far=%d spot=%d" % (int(out[0, 0]), int(out[0, 63]), int(out[31, 31]))
""")


def _c04(m):
    ok = _i(m, "corner") < 20 and _i(m, "far") < 40 and _i(m, "spot") > 100
    return ok, f"rolling-ball flattens the x ramp but keeps the bright square (got {m})"


_S05 = _script("""
imp = IJ.createImage("cal", "8-bit black", 32, 32, 1)
IJ.run(imp, "Set Scale...", "distance=10 known=1 unit=um")
cal = imp.getCalibration()
unit = cal.getUnit()
result = "pw=%.6f ph=%.6f unitok=%d scaled=%d" % (
    cal.pixelWidth, cal.pixelHeight,
    int(unit in ("um", u"µm", "micron", "microns")), int(bool(cal.scaled())))
""")


def _c05(m):
    ok = (_near(_f(m, "pw"), 0.1, 1e-9) and _near(_f(m, "ph"), 0.1, 1e-9)
          and _i(m, "unitok") == 1 and _i(m, "scaled") == 1)
    return ok, f"10 px = 1 um -> pixelWidth 0.1 (got {m})"


_S06 = _script("""
Prefs.set("corpus.alpha", 17)
Prefs.set("corpus.flag", True)
Prefs.set("corpus.name", "plate7")
result = "alpha=%d flag=%d name=%s missing=%d" % (
    int(Prefs.get("corpus.alpha", 0)), int(bool(Prefs.get("corpus.flag", False))),
    Prefs.get("corpus.name", "none"), int(Prefs.get("corpus.absent", 5)))
""")


def _c06(m):
    ok = (_i(m, "alpha") == 17 and _i(m, "flag") == 1
          and m.get("name") == "plate7" and _i(m, "missing") == 5)
    return ok, f"Prefs round-trip int/bool/str and honour the default (got {m})"


_S07 = _script("""
titles = []
for i in range(3):
    imp = IJ.createImage("img%d" % i, "8-bit black", 16, 16, 1)
    imp.show()
    titles.append(imp.getTitle())
count = WindowManager.getImageCount()
IJ.selectWindow("img1")
cur = WindowManager.getCurrentImage()
by_title = WindowManager.getImage("img2")
result = "count=%d current=%s titles=%s named=%s" % (
    count, cur.getTitle(), ",".join(titles), by_title.getTitle())
""")


def _c07(m):
    ok = (_i(m, "count") == 3 and m.get("current") == "img1"
          and m.get("titles") == "img0,img1,img2" and m.get("named") == "img2")
    return ok, f"three shown images, selectWindow and getImage by title (got {m})"


_S08 = _script("""
imp = IJ.createImage("inv", "8-bit black", 16, 16, 1)
ip = imp.getProcessor()
ip.setColor(40)
ip.fillRect(0, 0, 16, 8)
IJ.run(imp, "Invert", "")
arr = imp.getProcessor().toNumpy()
result = "top=%d bottom=%d sum=%d" % (int(arr[0, 0]), int(arr[15, 0]), int(arr.sum()))
""")


def _c08(m):
    ok = (_i(m, "top") == 215 and _i(m, "bottom") == 255
          and _i(m, "sum") == 128 * 215 + 128 * 255)
    return ok, f"8-bit Invert maps 40->215 and 0->255 (got {m})"


# ===================================================================== 2. processors & pixels

CAT2 = "Processor & Pixel Programming"

_S09 = _script("""
from ij.process import ByteProcessor
ip = ByteProcessor(32, 32)
ip.setColor(255)
ip.fillRect(8, 8, 10, 10)
hist = ip.getHistogram()
result = "bg=%d fg=%d bits=%d pixel=%d corner=%d" % (
    int(hist[0]), int(hist[255]), ip.getBitDepth(), ip.getPixel(10, 10), ip.getPixel(0, 0))
""")


def _c09(m):
    ok = (_i(m, "bg") == 1024 - 100 and _i(m, "fg") == 100 and _i(m, "bits") == 8
          and _i(m, "pixel") == 255 and _i(m, "corner") == 0)
    return ok, f"ByteProcessor 10x10 fill -> histogram[255] == 100 (got {m})"


_S10 = _script("""
import numpy as np
from ij.process import ShortProcessor
arr = np.arange(16 * 16, dtype=np.uint16).reshape(16, 16)
ip = ShortProcessor(16, 16, arr)
st = ip.getStatistics()
ip.putPixel(0, 0, 60000)
result = "min=%d max=%d mean=%.4f bits=%d poke=%d" % (
    int(st.min), int(st.max), st.mean, ip.getBitDepth(), ip.getPixel(0, 0))
""")


def _c10(m):
    ok = (_i(m, "min") == 0 and _i(m, "max") == 255 and _near(_f(m, "mean"), 127.5, 1e-6)
          and _i(m, "bits") == 16 and _i(m, "poke") == 60000)
    return ok, f"ShortProcessor over arange(256): mean 127.5, 16-bit poke holds (got {m})"


_S11 = _script("""
import numpy as np
from ij.process import FloatProcessor
ip = FloatProcessor(8, 8, np.full((8, 8), 4.0, dtype=np.float32))
ip.multiply(2.5)
ip.add(1.0)
before = float(ip.toNumpy()[0, 0])
ip.sqrt()
result = "bits=%d before=%.6f after=%.6f sum=%.4f" % (
    ip.getBitDepth(), before, float(ip.toNumpy()[0, 0]), float(ip.toNumpy().sum()))
""")


def _c11(m):
    ok = (_i(m, "bits") == 32 and _near(_f(m, "before"), 11.0, 1e-5)
          and _near(_f(m, "after"), 11.0 ** 0.5, 1e-5)
          and _near(_f(m, "sum"), 64 * 11.0 ** 0.5, 1e-3))
    return ok, f"4*2.5+1 = 11, sqrt(11) = 3.3166 over 64 px (got {m})"


_S12 = _script("""
from ij.process import ColorProcessor
cp = ColorProcessor(16, 16)
cp.setColor(0x20A0FF)
cp.fillRect(0, 0, 16, 16)
r, g, b = cp.getRGB()
cp.setRGB(r, g, b)
result = "bits=%d r=%d g=%d b=%d packed=%d" % (
    cp.getBitDepth(), int(r[0, 0]), int(g[0, 0]), int(b[0, 0]),
    int(cp.getPixel(3, 3) & 0xFFFFFF))
""")


def _c12(m):
    ok = (_i(m, "bits") == 24 and _i(m, "r") == 0x20 and _i(m, "g") == 0xA0
          and _i(m, "b") == 0xFF and _i(m, "packed") == 0x20A0FF)
    return ok, f"ColorProcessor channel split of 0x20A0FF (got {m})"


_S13 = _script("""
import numpy as np
from ij.process import Blitter, ByteProcessor
a = ByteProcessor(16, 16, np.full((16, 16), 100, dtype=np.uint8))
b = ByteProcessor(16, 16, np.full((16, 16), 200, dtype=np.uint8))
a.copyBits(b, 0, 0, Blitter.ADD)
added = int(a.getPixel(0, 0))
c = ByteProcessor(16, 16, np.full((16, 16), 100, dtype=np.uint8))
c.copyBits(b, 0, 0, Blitter.SUBTRACT)
d = ByteProcessor(16, 16, np.full((16, 16), 100, dtype=np.uint8))
d.copyBits(b, 8, 0, Blitter.COPY)
result = "add=%d sub=%d left=%d right=%d" % (
    added, int(c.getPixel(0, 0)), int(d.getPixel(0, 0)), int(d.getPixel(10, 0)))
""")


def _c13(m):
    ok = (_i(m, "add") == 255 and _i(m, "sub") == 0
          and _i(m, "left") == 100 and _i(m, "right") == 200)
    return ok, f"8-bit Blitter ADD/SUBTRACT clamp, COPY at x=8 (got {m})"


_S14 = _script("""
from ij.process import LUT
lut = LUT.createLutFromColor((0, 255, 0))
result = "size=%d topr=%d topg=%d topb=%d gray=%d" % (
    lut.getMapSize(), lut.getRed(255), lut.getGreen(255), lut.getBlue(255),
    int(bool(lut.isGrayscale())))
""")


def _c14(m):
    ok = (_i(m, "size") == 256 and _i(m, "topr") == 0 and _i(m, "topg") == 255
          and _i(m, "topb") == 0 and _i(m, "gray") == 0)
    return ok, f"green LUT ramps 0..255 only in the green channel (got {m})"


_S15 = _script("""
import numpy as np
from ij.process import AutoThresholder
hist = np.zeros(256, dtype=np.int64)
hist[30] = 1000
hist[200] = 1000
at = AutoThresholder()
otsu = at.getThreshold("Otsu", hist)
default = at.getThreshold("Default", hist)
result = "otsu=%d default=%d methods=%d" % (
    otsu, default, len(AutoThresholder.getMethods()))
""")


def _c15(m):
    ok = (30 <= _i(m, "otsu") < 200 and 30 <= _i(m, "default") < 200
          and _i(m, "methods") >= 16)
    return ok, f"Otsu/Default split a 30/200 bimodal histogram between the modes (got {m})"


_S16 = _script("""
import numpy as np
from ij.process import ByteProcessor, FloodFiller
arr = np.zeros((32, 32), dtype=np.uint8)
arr[4:28, 4] = 255
arr[4:28, 27] = 255
arr[4, 4:28] = 255
arr[27, 4:28] = 255
ip = ByteProcessor(32, 32, arr)
ip.setColor(128)
ff = FloodFiller(ip)
filled = ff.fill(16, 16)
out = ip.toNumpy()
result = "ok=%d inside=%d outside=%d count=%d" % (
    int(bool(filled)), int(out[16, 16]), int(out[0, 0]), int((out == 128).sum()))
""")


def _c16(m):
    ok = (_i(m, "ok") == 1 and _i(m, "inside") == 128 and _i(m, "outside") == 0
          and _i(m, "count") == 22 * 22)
    return ok, f"flood fill of the 22x22 interior of a 24x24 box outline (got {m})"


_S17 = _script("""
import numpy as np
from ij.process import ByteProcessor, ImageStatistics
arr = np.zeros((16, 16), dtype=np.uint8)
arr[:8, :] = 10
arr[8:, :] = 30
ip = ByteProcessor(16, 16, arr)
st = ImageStatistics.getStatistics(ip)
result = "mean=%.6f min=%d max=%d npx=%d sd=%.6f" % (
    st.mean, int(st.min), int(st.max), int(st.pixelCount), st.stdDev)
""")


def _c17(m):
    ok = (_near(_f(m, "mean"), 20.0, 1e-9) and _i(m, "min") == 10 and _i(m, "max") == 30
          and _i(m, "npx") == 256 and _near(_f(m, "sd"), 10.0196, 1e-3))
    return ok, f"half 10 / half 30 -> mean 20, sample sd 10.0196 (got {m})"


_S18 = _script("""
import numpy as np
from ij.process import StackStatistics
stack = ImageStack(8, 8)
for v in (10, 20, 30, 40):
    stack.addSlice("s%d" % v, np.full((8, 8), v, dtype=np.uint8))
imp = ImagePlus("stk", np.zeros((8, 8), dtype=np.uint8))
imp.setStack(stack)
st = StackStatistics(imp)
result = "n=%d mean=%.6f min=%d max=%d npx=%d" % (
    imp.getStackSize(), st.mean, int(st.min), int(st.max), int(st.pixelCount))
""")


def _c18(m):
    ok = (_i(m, "n") == 4 and _near(_f(m, "mean"), 25.0, 1e-9)
          and _i(m, "min") == 10 and _i(m, "max") == 40 and _i(m, "npx") == 4 * 64)
    return ok, f"StackStatistics over 4 flat slices -> mean 25 across 256 px (got {m})"


# ===================================================================== 3. stacks & plugin algebra

CAT3 = "Stacks & Plugin Algebra"

_S19 = _script("""
import numpy as np
from ij.plugin import ZProjector
stack = ImageStack(8, 8)
for v in (10, 20, 60, 100):
    stack.addSlice("s", np.full((8, 8), v, dtype=np.uint8))
imp = ImagePlus("z", np.zeros((8, 8), dtype=np.uint8))
imp.setStack(stack)
mx = ZProjector.run(imp, "max")
av = ZProjector.run(imp, "avg")
sm = ZProjector.run(imp, "sum")
result = "max=%d avg=%.4f sum=%.4f slices=%d" % (
    int(mx.getProcessor().toNumpy()[0, 0]),
    float(av.getProcessor().toNumpy()[0, 0]),
    float(sm.getProcessor().toNumpy()[0, 0]),
    mx.getStackSize())
""")


def _c19(m):
    ok = (_i(m, "max") == 100 and _near(_f(m, "avg"), 47.5, 0.5)
          and _near(_f(m, "sum"), 190.0, 1e-3) and _i(m, "slices") == 1)
    return ok, f"MAX 100, AVG 47.5, SUM 190 over 10/20/60/100 (got {m})"


_S20 = _script("""
import numpy as np
from ij.plugin import ChannelSplitter
stack = ImageStack(8, 8)
for v in (11, 22, 33):
    stack.addSlice("c", np.full((8, 8), v, dtype=np.uint8))
imp = ImagePlus("multi", np.zeros((8, 8), dtype=np.uint8))
imp.setStack(stack)
imp.setDimensions(3, 1, 1)
chans = ChannelSplitter.split(imp)
c2 = ImageStack(ChannelSplitter.getChannel(imp, 2))
result = "n=%d v1=%d v2=%d v3=%d getc2=%d" % (
    len(chans),
    int(chans[0].getProcessor().toNumpy()[0, 0]),
    int(chans[1].getProcessor().toNumpy()[0, 0]),
    int(chans[2].getProcessor().toNumpy()[0, 0]),
    int(c2.getProcessor(1).toNumpy()[0, 0]))
""")


def _c20(m):
    ok = (_i(m, "n") == 3 and _i(m, "v1") == 11 and _i(m, "v2") == 22
          and _i(m, "v3") == 33 and _i(m, "getc2") == 22)
    return ok, f"ChannelSplitter yields 3 single-channel images 11/22/33 (got {m})"


_S21 = _script("""
import numpy as np
from ij.plugin import RGBStackMerge
red = ImagePlus("red", np.full((8, 8), 90, dtype=np.uint8))
green = ImagePlus("green", np.full((8, 8), 150, dtype=np.uint8))
merged = RGBStackMerge.mergeChannels([red, green], True)
result = "c=%d z=%d t=%d w=%d" % (
    merged.getNChannels(), merged.getNSlices(), merged.getNFrames(), merged.getWidth())
""")


def _c21(m):
    ok = (_i(m, "c") == 2 and _i(m, "z") == 1 and _i(m, "t") == 1 and _i(m, "w") == 8)
    return ok, f"mergeChannels of 2 images -> a 2-channel 8-px-wide composite (got {m})"


_S22 = _script("""
import numpy as np
from ij.plugin import Duplicator
stack = ImageStack(8, 8)
for v in range(1, 7):
    stack.addSlice("s", np.full((8, 8), v * 10, dtype=np.uint8))
imp = ImagePlus("dup", np.zeros((8, 8), dtype=np.uint8))
imp.setStack(stack)
sub = Duplicator().run(imp, 2, 4)
whole = Duplicator().run(imp)
result = "n=%d first=%d last=%d full=%d" % (
    sub.getStackSize(),
    int(sub.getStack().getProcessor(1).toNumpy()[0, 0]),
    int(sub.getStack().getProcessor(3).toNumpy()[0, 0]),
    whole.getStackSize())
""")


def _c22(m):
    ok = (_i(m, "n") == 3 and _i(m, "first") == 20 and _i(m, "last") == 40
          and _i(m, "full") == 6)
    return ok, f"Duplicator slices 2..4 -> 3 slices valued 20..40 (got {m})"


_S23 = _script("""
import numpy as np
from ij.plugin import ImageCalculator
a = ImagePlus("a", np.full((8, 8), 200, dtype=np.uint8))
b = ImagePlus("b", np.full((8, 8), 50, dtype=np.uint8))
diff = ImageCalculator.run(a, b, "subtract create")
summed = ImageCalculator.run(a, b, "add create")
result = "diff=%d add=%d atitle=%d" % (
    int(diff.getProcessor().toNumpy()[0, 0]),
    int(summed.getProcessor().toNumpy()[0, 0]),
    int(a.getProcessor().toNumpy()[0, 0]))
""")


def _c23(m):
    ok = _i(m, "diff") == 150 and _i(m, "add") == 250 and _i(m, "atitle") == 200
    return ok, f"200-50 = 150, 200+50 = 250, 'create' leaves a untouched (got {m})"


_S24 = _script("""
import numpy as np
from ij.plugin import Concatenator
a = ImagePlus("a", np.full((8, 8), 5, dtype=np.uint8))
b = ImagePlus("b", np.full((8, 8), 9, dtype=np.uint8))
cat = Concatenator().concatenate([a, b], True)
st = cat.getStack()
result = "n=%d s1=%d s2=%d" % (
    cat.getStackSize(),
    int(st.getProcessor(1).toNumpy()[0, 0]),
    int(st.getProcessor(2).toNumpy()[0, 0]))
""")


def _c24(m):
    ok = _i(m, "n") == 2 and _i(m, "s1") == 5 and _i(m, "s2") == 9
    return ok, f"Concatenator joins 2 singles into a 2-slice stack (got {m})"


_S25 = _script("""
import numpy as np
from ij.plugin import HyperStackConverter
stack = ImageStack(8, 8)
for i in range(12):
    stack.addSlice("s", np.full((8, 8), i, dtype=np.uint8))
imp = ImagePlus("hs", np.zeros((8, 8), dtype=np.uint8))
imp.setStack(stack)
hyper = HyperStackConverter.toHyperStack(imp, 2, 3, 2, "xyczt", "color")
result = "c=%d z=%d t=%d n=%d hyper=%d" % (
    hyper.getNChannels(), hyper.getNSlices(), hyper.getNFrames(),
    hyper.getStackSize(), int(bool(hyper.isHyperStack())))
""")


def _c25(m):
    ok = (_i(m, "c") == 2 and _i(m, "z") == 3 and _i(m, "t") == 2
          and _i(m, "n") == 12 and _i(m, "hyper") == 1)
    return ok, f"12 slices -> c=2, z=3, t=2 hyperstack (got {m})"


_S26 = _script("""
import numpy as np
from ij.plugin import MontageMaker
stack = ImageStack(10, 10)
for v in (10, 20, 30, 40):
    stack.addSlice("s", np.full((10, 10), v, dtype=np.uint8))
imp = ImagePlus("mont", np.zeros((10, 10), dtype=np.uint8))
imp.setStack(stack)
mont = MontageMaker().makeMontage2(imp, 2, 2, 1.0, 1, 4, 1, 0, False)
arr = mont.getProcessor().toNumpy()
result = "w=%d h=%d tl=%d tr=%d bl=%d br=%d" % (
    mont.getWidth(), mont.getHeight(),
    int(arr[5, 5]), int(arr[5, 15]), int(arr[15, 5]), int(arr[15, 15]))
""")


def _c26(m):
    ok = (_i(m, "w") == 20 and _i(m, "h") == 20 and _i(m, "tl") == 10
          and _i(m, "tr") == 20 and _i(m, "bl") == 30 and _i(m, "br") == 40)
    return ok, f"2x2 montage of 10x10 tiles in slice order (got {m})"


# ===================================================================== 4. ROIs, overlays & plots

CAT4 = "ROIs, Overlays & Plots"

_S27 = _script("""
import numpy as np
from ij.gui import Roi
arr = np.zeros((32, 32), dtype=np.uint8)
arr[8:16, 8:16] = 90
imp = ImagePlus("roi", arr)
imp.setRoi(Roi(8, 8, 8, 8))
st = imp.getStatistics()
b = imp.getRoi().getBounds()
result = "x=%d y=%d w=%d h=%d mean=%.4f type=%d" % (
    b[0], b[1], b[2], b[3], st.mean, imp.getRoi().getType())
""")


def _c27(m):
    ok = (_i(m, "x") == 8 and _i(m, "y") == 8 and _i(m, "w") == 8 and _i(m, "h") == 8
          and _near(_f(m, "mean"), 90.0, 1e-6) and _i(m, "type") == 0)
    return ok, f"rect ROI restricts statistics to the 90-valued block (got {m})"


_S28 = _script("""
from ij.gui import OvalRoi
r = OvalRoi(4, 4, 20, 20)
b = r.getBounds()
result = "type=%d inside=%d outside=%d w=%d area=%d" % (
    r.getType(), int(bool(r.contains(14, 14))), int(bool(r.contains(2, 2))),
    b[2], int(r.getFloatPolygon() is not None))
""")


def _c28(m):
    ok = (_i(m, "type") == 1 and _i(m, "inside") == 1 and _i(m, "outside") == 0
          and _i(m, "w") == 20 and _i(m, "area") == 1)
    return ok, f"OvalRoi contains its centre but not its bounding corner (got {m})"


_S29 = _script("""
import numpy as np
from ij.gui import Roi, ShapeRoi
a = ShapeRoi(Roi(0, 0, 10, 10))
b = ShapeRoi(Roi(5, 0, 10, 10))
union = ShapeRoi(Roi(0, 0, 10, 10)).or_(ShapeRoi(Roi(5, 0, 10, 10)))
inter = ShapeRoi(Roi(0, 0, 10, 10)).and_(ShapeRoi(Roi(5, 0, 10, 10)))
sub = ShapeRoi(Roi(0, 0, 10, 10)).not_(ShapeRoi(Roi(5, 0, 10, 10)))
def area(sr):
    mask = sr.getMask()
    if mask is None:          # ij1 Roi.getMask() is null for rectangular shapes
        b = sr.getBounds()
        return int(b[2]) * int(b[3])
    return int((np.asarray(mask) > 0).sum())
result = "a=%d b=%d union=%d inter=%d sub=%d" % (
    area(a), area(b), area(union), area(inter), area(sub))
""")


def _c29(m):
    ok = (_i(m, "a") == 100 and _i(m, "b") == 100 and _i(m, "union") == 150
          and _i(m, "inter") == 50 and _i(m, "sub") == 50)
    return ok, f"two 10x10 squares overlapping by 5 -> 150/50/50 (got {m})"


_S30 = _script("""
import numpy as np
from ij.gui import Overlay, OvalRoi, Roi
imp = ImagePlus("ov", np.zeros((32, 32), dtype=np.uint8))
ov = Overlay()
ov.add(Roi(1, 1, 5, 5), "box")
ov.add(OvalRoi(10, 10, 6, 6), "disc")
imp.setOverlay(ov)
got = imp.getOverlay()
result = "size=%d n0=%s n1=%s t1=%d" % (
    got.size(), got.get(0).getName(), got.get(1).getName(), got.get(1).getType())
""")


def _c30(m):
    ok = (_i(m, "size") == 2 and m.get("n0") == "box" and m.get("n1") == "disc"
          and _i(m, "t1") == 1)
    return ok, f"Overlay keeps 2 named ROIs in insertion order (got {m})"


_S31 = _script("""
import numpy as np
from ij.gui import Wand
from ij.process import ByteProcessor
yy, xx = np.mgrid[0:40, 0:40]
arr = np.where((xx - 20) ** 2 + (yy - 20) ** 2 <= 64, 255, 0).astype(np.uint8)
ip = ByteProcessor(40, 40, arr)
w = Wand(ip)
w.autoOutline(20, 20)
xs = list(w.xpoints[:w.npoints])
ys = list(w.ypoints[:w.npoints])
result = "n=%d xmin=%d xmax=%d ymin=%d ymax=%d" % (
    w.npoints, min(xs), max(xs), min(ys), max(ys))
""")


def _c31(m):
    ok = (_i(m, "n") >= 4 and _i(m, "xmin") == 12 and _i(m, "xmax") == 29
          and _i(m, "ymin") == 12 and _i(m, "ymax") == 29)
    return ok, f"wand traces a radius-8 disc at (20,20) -> span 12..29 (got {m})"


_S32 = _script("""
from ij.gui import TextRoi
t = TextRoi(5, 7, "Cell 12")
t.setJustification(TextRoi.CENTER)
b = t.getBounds()
result = "text=%s just=%d x=%d y=%d" % (
    t.getText().strip().replace(" ", "_"), t.getJustification(), b[0], b[1])
""")


def _c32(m):
    ok = (m.get("text") == "Cell_12" and _i(m, "just") == 1
          and _i(m, "x") == 5 and _i(m, "y") == 7)
    return ok, f"TextRoi keeps its text, CENTER justification and origin (got {m})"


_S33 = _script("""
from ij.gui import Plot
xs = [0.0, 1.0, 2.0, 3.0, 4.0]
ys = [0.0, 1.0, 4.0, 9.0, 16.0]
p = Plot("squares", "x", "y", xs, ys)
p.setLimits(0.0, 4.0, 0.0, 16.0)
p.addPoints([0.0, 4.0], [16.0, 0.0], Plot.CIRCLE)
ip = p.getProcessor()
result = "w=%d h=%d n=%d" % (ip.getWidth(), ip.getHeight(), len(ys))
""")


def _c33(m):
    ok = _i(m, "w") > 100 and _i(m, "h") > 100 and _i(m, "n") == 5
    return ok, f"Plot renders a processor larger than 100x100 (got {m})"


_S34 = _script("""
import numpy as np
from ij.gui import Line, ProfilePlot
arr = np.tile(np.arange(20, dtype=np.uint8) * 10, (20, 1))
imp = ImagePlus("prof", arr)
imp.setRoi(Line(0, 10, 19, 10))
pp = ProfilePlot(imp)
prof = list(pp.getProfile())
result = "n=%d first=%.4f last=%.4f max=%.4f" % (
    len(prof), prof[0], prof[-1], max(prof))
""")


def _c34(m):
    ok = (_i(m, "n") == 20 and _near(_f(m, "first"), 0.0, 1e-6)
          and _near(_f(m, "last"), 190.0, 1e-6) and _near(_f(m, "max"), 190.0, 1e-6))
    return ok, f"horizontal line profile over a 0..190 ramp (got {m})"


# ===================================================================== 5. segmentation & measurement

CAT5 = "Segmentation & Measurement"

_SEG_SETUP = """
import numpy as np
yy, xx = np.mgrid[0:64, 0:64]
arr = np.zeros((64, 64), dtype=np.uint8)
for cx, cy in ((16, 16), (48, 16), (16, 48), (48, 48)):
    arr[(xx - cx) ** 2 + (yy - cy) ** 2 <= 36] = 255
"""

_S35 = _script(_SEG_SETUP + """
from ij.measure import Measurements, ResultsTable
from ij.plugin.filter import ParticleAnalyzer
imp = ImagePlus("particles", arr)
rt = ResultsTable()
pa = ParticleAnalyzer(ParticleAnalyzer.SHOW_NONE, Measurements.AREA | Measurements.CENTROID,
                      rt, 5.0, float("inf"))
pa.analyze(imp)
areas = sorted(rt.getColumn("Area"))
result = "rows=%d amin=%.1f amax=%.1f total=%.1f" % (
    rt.size(), areas[0], areas[-1], sum(areas))
""")


def _c35(m):
    ok = (_i(m, "rows") == 4 and _near(_f(m, "amin"), 113.0, 4.0)
          and _near(_f(m, "amax"), 113.0, 4.0) and _near(_f(m, "total"), 452.0, 16.0))
    return ok, f"4 radius-6 discs -> 4 rows of ~113 px each (got {m})"


_S36 = _script(_SEG_SETUP + """
from ij.measure import Measurements, ResultsTable
from ij.plugin.filter import ParticleAnalyzer
from ij.plugin.frame import RoiManager
imp = ImagePlus("particles", arr)
rm = RoiManager(False)
rm.reset()
ParticleAnalyzer.setRoiManager(rm)
rt = ResultsTable()
pa = ParticleAnalyzer(ParticleAnalyzer.ADD_TO_MANAGER, Measurements.AREA, rt, 5.0, float("inf"))
pa.analyze(imp)
rois = rm.getRoisAsArray()
bounds = sorted([tuple(r.getBounds()) for r in rois])
result = "count=%d rows=%d firstx=%d firsty=%d" % (
    rm.getCount(), rt.size(), bounds[0][0], bounds[0][1])
""")


def _c36(m):
    ok = (_i(m, "count") == 4 and _i(m, "rows") == 4
          and _i(m, "firstx") == 10 and _i(m, "firsty") == 10)
    return ok, f"ParticleAnalyzer adds 4 ROIs, the first at (10,10) (got {m})"


_S37 = _script("""
import numpy as np
from ij.gui import Roi
from ij.measure import Measurements
from ij.plugin.filter import Analyzer
arr = np.zeros((32, 32), dtype=np.uint8)
arr[4:12, 4:12] = 80
imp = ImagePlus("meas", arr)
imp.setRoi(Roi(4, 4, 8, 8))
Analyzer.setMeasurements(Measurements.AREA | Measurements.MEAN | Measurements.MIN_MAX)
rt = Analyzer.getResultsTable()
rt.reset()
an = Analyzer(imp)
an.measure()
result = "rows=%d area=%.3f mean=%.4f min=%.1f max=%.1f" % (
    rt.size(), rt.getValue("Area", 0), rt.getValue("Mean", 0),
    rt.getValue("Min", 0), rt.getValue("Max", 0))
""")


def _c37(m):
    ok = (_i(m, "rows") == 1 and _near(_f(m, "area"), 64.0, 1e-6)
          and _near(_f(m, "mean"), 80.0, 1e-6) and _near(_f(m, "min"), 80.0, 1e-6)
          and _near(_f(m, "max"), 80.0, 1e-6))
    return ok, f"Analyzer on an 8x8 ROI of 80s -> area 64, mean 80 (got {m})"


_S38 = _script("""
import numpy as np
from ij.process import ByteProcessor, wrap_processor
from ij.plugin.filter import EDM
yy, xx = np.mgrid[0:48, 0:48]
arr = np.zeros((48, 48), dtype=np.uint8)
arr[(xx - 18) ** 2 + (yy - 24) ** 2 <= 100] = 255
arr[(xx - 30) ** 2 + (yy - 24) ** 2 <= 100] = 255
before = int((arr > 0).sum())
ip = ByteProcessor(48, 48, arr)
out = wrap_processor(EDM().toWatershed(ip)).toNumpy()
after = int((out > 0).sum())
col = out[24, 23:26]
result = "before=%d after=%d cut=%d" % (before, after, int((col == 0).any()))
""")


def _c38(m):
    ok = (_i(m, "before") > _i(m, "after") and _i(m, "cut") == 1
          and _i(m, "after") > 0)
    return ok, f"watershed cuts the two overlapping discs apart at x~24 (got {m})"


_S39 = _script("""
import numpy as np
from ij.process import FloatProcessor
from ij.plugin.filter import MaximumFinder
yy, xx = np.mgrid[0:64, 0:64]
img = np.zeros((64, 64), dtype=np.float32)
for cx, cy in ((16, 16), (48, 16), (32, 48)):
    img += 200.0 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / 8.0)
ip = FloatProcessor(64, 64, img)
pts = MaximumFinder().getMaxima(ip, 50.0, False)
xs = sorted(int(p[0]) for p in pts)
result = "n=%d xmin=%d xmax=%d" % (len(pts), xs[0], xs[-1])
""")


def _c39(m):
    ok = _i(m, "n") == 3 and _i(m, "xmin") == 16 and _i(m, "xmax") == 48
    return ok, f"3 Gaussian peaks found at x = 16, 32, 48 (got {m})"


_S40 = _script("""
import numpy as np
from ij.process import FloatProcessor
from ij.plugin.filter import GaussianBlur
img = np.zeros((64, 64), dtype=np.float32)
img[32, 32] = 500.0
ip = FloatProcessor(64, 64, img)
GaussianBlur().blurGaussian(ip, 3.0, 3.0, 0.002)
out = ip.toNumpy()
result = "sum=%.3f peak=%.4f centre=%d edge=%.6f" % (
    float(out.sum()), float(out.max()), int(out.argmax()), float(out[0, 0]))
""")


def _c40(m):
    ok = (_near(_f(m, "sum"), 500.0, 1.0) and _i(m, "centre") == 32 * 64 + 32
          and _f(m, "peak") < 20.0 and _f(m, "edge") < 1e-3)
    return ok, f"sigma-3 blur of a 500 delta conserves mass, peak <20 (got {m})"


_S41 = _script("""
import numpy as np
from ij.process import ByteProcessor, wrap_processor
from ij.plugin.filter import RankFilters
arr = np.full((32, 32), 50, dtype=np.uint8)
arr[10, 10] = 255
arr[20, 20] = 0
ip = ByteProcessor(32, 32, arr)
med = wrap_processor(RankFilters().rank(ip, 2.0, RankFilters.MEDIAN)).toNumpy()
ip2 = ByteProcessor(32, 32, np.full((32, 32), 50, dtype=np.uint8))
ip2.putPixel(5, 5, 255)
dil = wrap_processor(RankFilters().rank(ip2, 2.0, RankFilters.MAX)).toNumpy()
result = "salt=%d pepper=%d flat=%d maxspread=%d" % (
    int(med[10, 10]), int(med[20, 20]), int(med[0, 15]),
    int((dil == 255).sum()))
""")


def _c41(m):
    ok = (_i(m, "salt") == 50 and _i(m, "pepper") == 50 and _i(m, "flat") == 50
          and _i(m, "maxspread") > 1)
    return ok, f"radius-2 median kills salt & pepper; MAX dilates the 255 (got {m})"


_S42 = _script("""
import numpy as np
from ij.process import ByteProcessor, FloatProcessor, wrap_processor
from ij.plugin.filter import BackgroundSubtracter, Convolver
img = np.zeros((32, 32), dtype=np.float32)
img[10:14, 10:14] = 100.0
ip = FloatProcessor(32, 32, img)
conv = Convolver()
conv.setNormalize(True)
out = wrap_processor(conv.convolve(ip, [1.0] * 9, 3, 3)).toNumpy()
yy, xx = np.mgrid[0:32, 0:32]
bg = (10 + 1.5 * xx).astype(np.uint8)
bg[15:19, 15:19] = 220
bip = ByteProcessor(32, 32, bg)
flat = wrap_processor(BackgroundSubtracter().rollingBallBackground(
    bip, 12.0, False, False, False, True, True)).toNumpy()
result = "csum=%.3f cmid=%.4f corner=%d spot=%d" % (
    float(out.sum()), float(out[12, 12]), int(flat[0, 0]), int(flat[16, 16]))
""")


def _c42(m):
    ok = (_near(_f(m, "csum"), 1600.0, 1.0) and _near(_f(m, "cmid"), 100.0, 1e-3)
          and _i(m, "corner") < 10 and _i(m, "spot") > 100)
    return ok, f"normalized 3x3 mean conserves 1600; rolling ball flattens the ramp (got {m})"


# ===================================================================== 6. GenericDialog batch options

CAT6 = "GenericDialog Batch Parameters"

_S43 = _script("""
from ij.gui import GenericDialog
from pyfiji.ij1 import macro
macro.set_options("sigma=2.5 radius=8")
gd = GenericDialog("Blur Options")
gd.addNumericField("Sigma:", 1.0, 2)
gd.addNumericField("Radius:", 3.0, 0)
gd.showDialog()
sigma = gd.getNextNumber()
radius = gd.getNextNumber()
result = "canceled=%d sigma=%.4f radius=%.4f" % (
    int(bool(gd.wasCanceled())), sigma, radius)
""")


def _c43(m):
    ok = (_i(m, "canceled") == 0 and _near(_f(m, "sigma"), 2.5, 1e-9)
          and _near(_f(m, "radius"), 8.0, 1e-9))
    return ok, f"macro options drive two numeric fields (got {m})"


_S44 = _script("""
from ij.gui import GenericDialog
from pyfiji.ij1 import macro
macro.set_options("label=plateB subtract")
gd = GenericDialog("Batch")
gd.addStringField("Label:", "none")
gd.addCheckbox("Subtract", False)
gd.showDialog()
label = gd.getNextString()
flag = gd.getNextBoolean()
result = "label=%s flag=%d ok=%d" % (label, int(bool(flag)), int(bool(gd.wasOKed())))
""")


def _c44(m):
    ok = m.get("label") == "plateB" and _i(m, "flag") == 1 and _i(m, "ok") == 1
    return ok, f"a string field and a bare checkbox keyword (got {m})"


_S45 = _script("""
from ij.gui import GenericDialog
from pyfiji.ij1 import macro
macro.set_options("method=Otsu")
gd = GenericDialog("Threshold")
gd.addChoice("Method:", ["Default", "Otsu", "Huang"], "Default")
gd.showDialog()
choice = gd.getNextChoice()
macro.set_options("method=Huang")
gd2 = GenericDialog("Threshold")
gd2.addChoice("Method:", ["Default", "Otsu", "Huang"], "Default")
gd2.showDialog()
idx = gd2.getNextChoiceIndex()
result = "choice=%s idx=%d" % (choice, idx)
""")


def _c45(m):
    ok = m.get("choice") == "Otsu" and _i(m, "idx") == 2
    return ok, f"choice fields resolve by label then by index (got {m})"


_S46 = _script("""
import numpy as np
from ij.gui import GenericDialog
from pyfiji.ij1 import macro
macro.set_options("sigma=1.5 value=70")
gd = GenericDialog("Pipeline")
gd.addNumericField("Sigma:", 0.0, 2)
gd.addNumericField("Value:", 0.0, 0)
gd.showDialog()
sigma = gd.getNextNumber()
value = gd.getNextNumber()
imp = ImagePlus("param", np.zeros((32, 32), dtype=np.uint8))
ip = imp.getProcessor()
ip.setColor(int(value))
ip.fillRect(8, 8, 8, 8)
ip.blurGaussian(sigma)
arr = ip.toNumpy()
result = "sigma=%.4f value=%d centre=%d sum=%d" % (
    sigma, int(value), int(arr[12, 12]), int(arr.sum()))
""")


def _c46(m):
    ok = (_near(_f(m, "sigma"), 1.5, 1e-9) and _i(m, "value") == 70
          and 60 <= _i(m, "centre") <= 70 and 4000 <= _i(m, "sum") <= 4600)
    return ok, f"options feed a fill + blur pipeline; 64*70 = 4480 conserved (got {m})"


# ===================================================================== 7. NumPy interop (fijera.api)

CAT7 = "NumPy Interop (fijera.api)"

_S47 = _script("""
import numpy as np
from fijera import api
from ij._wrap import unwrap
imp = ImagePlus("zero", np.full((16, 16), 7, dtype=np.uint8))
IJ.run(imp, "Add...", "value=20")
view = api.to_numpy(unwrap(imp))
mean_after_run = float(view.mean())
view[0, 0] = 99
copy = api.to_numpy(unwrap(imp), copy=True)
copy[1, 1] = 42
result = "shared=%d dtype=%s shape=%d copy_isolated=%d run=%.4f" % (
    int(imp.getProcessor().toNumpy()[0, 0] == 99), str(view.dtype),
    view.shape[0] * view.shape[1],
    int(imp.getProcessor().toNumpy()[1, 1] == 27), mean_after_run)
""")


def _c47(m):
    ok = (_i(m, "shared") == 1 and m.get("dtype") == "uint8"
          and _i(m, "shape") == 256 and _i(m, "copy_isolated") == 1
          and _near(_f(m, "run"), 27.0, 1e-6))
    return ok, f"IJ.run('Add...') lands, to_numpy is zero-copy, copy=True isolated (got {m})"


_S48 = _script("""
import numpy as np
from fijera import api
arr = np.arange(16 * 16, dtype=np.uint16).reshape(16, 16)
inner = api.from_numpy(arr, "from_np")
imp = ImagePlus(inner)
st = imp.getStatistics()
result = "w=%d h=%d bits=%d mean=%.4f title=%s" % (
    imp.getWidth(), imp.getHeight(), imp.getBitDepth(), st.mean, imp.getTitle())
""")


def _c48(m):
    ok = (_i(m, "w") == 16 and _i(m, "h") == 16 and _i(m, "bits") == 16
          and _near(_f(m, "mean"), 127.5, 1e-6) and m.get("title") == "from_np")
    return ok, f"from_numpy wraps a uint16 arange as a 16-bit ImagePlus (got {m})"


_S49 = _script("""
import numpy as np
from fijera import api
yy, xx = np.mgrid[0:64, 0:64]
img = np.zeros((64, 64), dtype=np.uint8)
for cx, cy in ((16, 16), (48, 16), (16, 48), (48, 48)):
    img[(xx - cx) ** 2 + (yy - cy) ** 2 <= 49] = 200
labels = api.segment_nuclei(img, min_distance=4, sigma=1.0, min_area=20)
ids = sorted(set(int(v) for v in np.unique(labels)) - {0})
sizes = sorted(int((labels == i).sum()) for i in ids)
result = "n=%d smin=%d smax=%d bg=%d" % (
    len(ids), sizes[0], sizes[-1], int((labels == 0).sum()))
""")


def _c49(m):
    ok = (_i(m, "n") == 4 and _i(m, "smin") >= 100 and _i(m, "smax") <= 200
          and _i(m, "bg") > 3000)
    return ok, f"segment_nuclei finds the 4 radius-7 discs (got {m})"


_S50 = _script("""
import numpy as np
from fijera import api
from ij.plugin.frame import RoiManager
labels = np.zeros((48, 48), dtype=np.int32)
labels[4:12, 4:12] = 1
labels[20:30, 20:30] = 2
labels[36:44, 36:44] = 3
rois = api.labels_to_rois(labels)
rm = RoiManager(False)
rm.reset()
for r in rois:
    rm.addRoi(r)
bounds = sorted(tuple(int(v) for v in r.getBounds()) for r in rm.getRoisAsArray())
round_trip = api.rois_to_labels([r for r in rois], (48, 48))
result = "n=%d count=%d b0=%d,%d,%d,%d b1w=%d objs=%d" % (
    len(rois), rm.getCount(), bounds[0][0], bounds[0][1], bounds[0][2], bounds[0][3],
    bounds[1][2], len(set(int(v) for v in np.unique(round_trip)) - {0}))
""")


def _c50(m):
    ok = (_i(m, "n") == 3 and _i(m, "count") == 3 and m.get("b0") == "4,4,8,8"
          and _i(m, "b1w") == 10 and _i(m, "objs") == 3)
    return ok, f"3 label squares -> 3 ROIs in the manager and back (got {m})"


# ===================================================================== corpus registry

SCRIPTS: tuple[ScriptSpec, ...] = (
    ScriptSpec("01_create_fill_statistics", CAT1, "createImage, fillRect & statistics", _S01, "", _c01),
    ScriptSpec("02_tiff_save_reopen", CAT1, "saveAsTiff / openImage round trip", _S02, "", _c02),
    ScriptSpec("03_run_gaussian_blur", CAT1, "IJ.run Gaussian Blur... conserves mass", _S03, "", _c03),
    ScriptSpec("04_run_subtract_background", CAT1, "IJ.run Subtract Background...", _S04, "", _c04),
    ScriptSpec("05_run_set_scale", CAT1, "IJ.run Set Scale... calibration", _S05, "", _c05),
    ScriptSpec("06_prefs_roundtrip", CAT1, "Prefs set/get of int, bool & string", _S06, "", _c06),
    ScriptSpec("07_window_manager_orchestration", CAT1, "WindowManager multi-image orchestration", _S07, "", _c07),
    ScriptSpec("08_run_invert", CAT1, "IJ.run Invert on 8-bit", _S08, "", _c08),
    ScriptSpec("09_byte_processor_fill", CAT2, "ByteProcessor fillRect & histogram", _S09, "", _c09),
    ScriptSpec("10_short_processor_stats", CAT2, "ShortProcessor statistics & putPixel", _S10, "", _c10),
    ScriptSpec("11_float_processor_math", CAT2, "FloatProcessor multiply/add/sqrt", _S11, "", _c11),
    ScriptSpec("12_color_processor_channels", CAT2, "ColorProcessor RGB channel split", _S12, "", _c12),
    ScriptSpec("13_blitter_modes", CAT2, "Blitter ADD / SUBTRACT / COPY", _S13, "", _c13),
    ScriptSpec("14_lut_from_color", CAT2, "LUT.createLutFromColor ramp", _S14, "", _c14),
    ScriptSpec("15_auto_thresholder", CAT2, "AutoThresholder on a bimodal histogram", _S15, "", _c15),
    ScriptSpec("16_flood_filler", CAT2, "FloodFiller inside a box outline", _S16, "", _c16),
    ScriptSpec("17_image_statistics", CAT2, "ImageStatistics mean & stdDev", _S17, "", _c17),
    ScriptSpec("18_stack_statistics", CAT2, "StackStatistics over 4 slices", _S18, "", _c18),
    ScriptSpec("19_zprojector_methods", CAT3, "ZProjector max / avg / sum", _S19, "", _c19),
    ScriptSpec("20_channel_splitter", CAT3, "ChannelSplitter.split & getChannel", _S20, "", _c20),
    ScriptSpec("21_rgb_stack_merge", CAT3, "RGBStackMerge.mergeChannels", _S21, "", _c21),
    ScriptSpec("22_duplicator_subrange", CAT3, "Duplicator slice subrange", _S22, "", _c22),
    ScriptSpec("23_image_calculator", CAT3, "ImageCalculator subtract / add create", _S23, "", _c23),
    ScriptSpec("24_concatenator", CAT3, "Concatenator joins two images", _S24, "", _c24),
    ScriptSpec("25_hyperstack_converter", CAT3, "HyperStackConverter.toHyperStack", _S25, "", _c25),
    ScriptSpec("26_montage_maker", CAT3, "MontageMaker 2x2 montage", _S26, "", _c26),
    ScriptSpec("27_rect_roi_statistics", CAT4, "Rect Roi restricted statistics", _S27, "", _c27),
    ScriptSpec("28_oval_roi_contains", CAT4, "OvalRoi contains & bounds", _S28, "", _c28),
    ScriptSpec("29_shape_roi_boolean", CAT4, "ShapeRoi OR / AND / NOT areas", _S29, "", _c29),
    ScriptSpec("30_overlay_named_rois", CAT4, "Overlay of two named ROIs", _S30, "", _c30),
    ScriptSpec("31_wand_auto_outline", CAT4, "Wand.autoOutline around a disc", _S31, "", _c31),
    ScriptSpec("32_text_roi", CAT4, "TextRoi text & justification", _S32, "", _c32),
    ScriptSpec("33_plot_render", CAT4, "Plot renders x^2 to a processor", _S33, "", _c33),
    ScriptSpec("34_profile_plot", CAT4, "ProfilePlot along a line ROI", _S34, "", _c34),
    ScriptSpec("35_particle_analyzer_table", CAT5, "ParticleAnalyzer -> ResultsTable", _S35, "", _c35),
    ScriptSpec("36_particle_analyzer_roi_manager", CAT5, "ParticleAnalyzer -> RoiManager", _S36, "", _c36),
    ScriptSpec("37_analyzer_measure", CAT5, "Analyzer.measure of a rect ROI", _S37, "", _c37),
    ScriptSpec("38_edm_watershed", CAT5, "EDM.toWatershed splits touching discs", _S38, "", _c38),
    ScriptSpec("39_maximum_finder", CAT5, "MaximumFinder.getMaxima on 3 peaks", _S39, "", _c39),
    ScriptSpec("40_gaussian_blur_filter", CAT5, "GaussianBlur.blurGaussian delta", _S40, "", _c40),
    ScriptSpec("41_rank_filters", CAT5, "RankFilters MEDIAN & MAX", _S41, "", _c41),
    ScriptSpec("42_convolver_background", CAT5, "Convolver & BackgroundSubtracter", _S42, "", _c42),
    ScriptSpec("43_dialog_numeric_options", CAT6, "GenericDialog numeric fields from options", _S43, "", _c43),
    ScriptSpec("44_dialog_string_checkbox", CAT6, "GenericDialog string & checkbox options", _S44, "", _c44),
    ScriptSpec("45_dialog_choice", CAT6, "GenericDialog choice by label & index", _S45, "", _c45),
    ScriptSpec("46_dialog_driven_pipeline", CAT6, "Options-driven fill + blur pipeline", _S46, "", _c46),
    ScriptSpec("47_to_numpy_zero_copy", CAT7, "IJ.run + api.to_numpy zero-copy view", _S47, "", _c47),
    ScriptSpec("48_from_numpy_wrap", CAT7, "api.from_numpy 16-bit wrap", _S48, "", _c48),
    ScriptSpec("49_segment_nuclei", CAT7, "api.segment_nuclei on 4 discs", _S49, "", _c49),
    ScriptSpec("50_labels_to_rois_manager", CAT7, "api.labels_to_rois -> RoiManager", _S50, "", _c50),
)

CATEGORIES = (CAT1, CAT2, CAT3, CAT4, CAT5, CAT6, CAT7)


# ===================================================================== runner

def run_single_script(spec: ScriptSpec, *, measure_memory: bool = True) -> ScriptRunResult:
    """Run one ``ScriptSpec`` through ``Macro_Runner.run_python`` in a temp workdir."""
    global _PYSIDE6_IMPORTED_BY_CORPUS
    had_pyside6 = "PySide6" in sys.modules
    ensure_headless_pyfiji()
    from pyfiji.ij1.macro_runner import Macro_Runner

    def _once(workdir: pathlib.Path, *, trace_mem: bool):
        reset_pyfiji_state()
        arg = str(workdir).replace("\\", "/") + ";" + spec.arg
        # Never clobber (or leave dangling) tracing that was already active.
        started_here = bool(trace_mem) and not tracemalloc.is_tracing()
        if started_here:
            tracemalloc.start()
        peak_kb: float | None = None
        t0 = time.perf_counter()
        err: str | None = None
        out: str | None = None
        try:
            try:
                out = Macro_Runner().run_python(spec.code, arg)
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"
            wall_ms = (time.perf_counter() - t0) * 1000.0
            if trace_mem and tracemalloc.is_tracing():
                _, peak_bytes = tracemalloc.get_traced_memory()
                peak_kb = peak_bytes / 1024.0
        finally:
            if started_here and tracemalloc.is_tracing():
                tracemalloc.stop()
        return out, wall_ms, peak_kb, err

    try:
        with tempfile.TemporaryDirectory(prefix=f"pyfiji_py_{spec.id}_") as td:
            out, wall_ms, _, err = _once(pathlib.Path(td), trace_mem=False)
            values = parse_result(out)
            if err is not None:
                passed, detail = False, f"script error: {err[:180]}"
            elif not values:
                passed, detail = False, "script returned no key=value result"
            else:
                try:
                    passed, detail = spec.check(values)
                except Exception as exc:
                    passed, detail = False, f"check failed: {type(exc).__name__}: {exc}"
            peak_kb: float | None = None
            if measure_memory:
                with tempfile.TemporaryDirectory(prefix=f"pyfiji_pymem_{spec.id}_") as td2:
                    out_m, _, peak_kb, err_m = _once(pathlib.Path(td2), trace_mem=True)
                if passed:
                    # The memory pass reruns the script under tracemalloc; it must also
                    # succeed, or the reported peak belongs to a failing run.
                    if err_m is not None:
                        passed, detail = False, f"memory pass script error: {err_m[:180]}"
                        err = err_m
                    else:
                        values_m = parse_result(out_m)
                        if not values_m:
                            passed, detail = False, "memory pass returned no key=value result"
                        else:
                            try:
                                passed_m, detail_m = spec.check(values_m)
                            except Exception as exc:
                                passed_m, detail_m = False, f"{type(exc).__name__}: {exc}"
                            if not passed_m:
                                passed, detail = False, f"memory pass check failed: {detail_m}"
            return ScriptRunResult(
                script_id=spec.id,
                category=spec.category,
                title=spec.title,
                passed=passed,
                detail=detail,
                wall_ms=wall_ms,
                peak_kb=peak_kb,
                values=values,
                error=err,
            )
    finally:
        if not had_pyside6 and "PySide6" in sys.modules:
            _PYSIDE6_IMPORTED_BY_CORPUS = True
        reset_pyfiji_state()


def run_corpus(
    specs: tuple[ScriptSpec, ...] = SCRIPTS,
    *,
    measure_memory: bool = True,
) -> list[ScriptRunResult]:
    global _PYSIDE6_IMPORTED_BY_CORPUS
    had_pyside6 = "PySide6" in sys.modules
    try:
        with isolated_pyfiji_runtime():
            return [run_single_script(s, measure_memory=measure_memory) for s in specs]
    finally:
        if not had_pyside6 and "PySide6" in sys.modules:
            _PYSIDE6_IMPORTED_BY_CORPUS = True


#: Backwards-compatible flag recording whether a Qt binding was already loaded before
#: this module finished importing.
_PYSIDE6_PRELOADED = _PYSIDE6_BEFORE_IMPORT
if not _PYSIDE6_BEFORE_IMPORT and "PySide6" in sys.modules:
    _PYSIDE6_IMPORTED_BY_CORPUS = True


def display_free() -> bool:
    """True when the corpus itself imported no Qt binding."""
    return not _PYSIDE6_IMPORTED_BY_CORPUS


def format_summary(results: list[ScriptRunResult]) -> str:
    lines = ["| # | script | category | ms | peak KB | result |",
             "|---|--------|----------|----|---------|--------|"]
    for i, r in enumerate(results, 1):
        peak = "-" if r.peak_kb is None else f"{r.peak_kb:.0f}"
        verdict = "PASS" if r.passed else f"FAIL: {r.detail}"
        lines.append(
            f"| {i:02d} | `{r.script_id}` | {r.category} | {r.wall_ms:.1f} | {peak} | {verdict} |"
        )
    n_pass = sum(1 for r in results if r.passed)
    lines.append("")
    lines.append(f"**{n_pass}/{len(results)} passed**, display-free: {display_free()}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the 50-script Fiji Python compatibility corpus."
    )
    parser.add_argument("--filter", default="",
                        help="Only run scripts whose id, title or category contains this substring.")
    parser.add_argument("--no-mem", action="store_true",
                        help="Skip the second-pass tracemalloc peak measurement.")
    parser.add_argument("--out", dest="json_out", default="",
                        help="Optional path to write the JSON report.")
    args = parser.parse_args(argv)

    specs = SCRIPTS
    if args.filter:
        q = args.filter.lower()
        specs = tuple(
            s for s in SCRIPTS
            if q in s.id.lower() or q in s.category.lower() or q in s.title.lower()
        )

    results = run_corpus(specs, measure_memory=not args.no_mem)
    print(format_summary(results))

    free = display_free()
    if args.json_out:
        payload = {
            "display_free": free,
            "pyside6_in_sys_modules": "PySide6" in sys.modules,
            "total": len(results),
            "passed": sum(1 for r in results if r.passed),
            "results": [dataclasses.asdict(r) for r in results],
        }
        pathlib.Path(args.json_out).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return 0 if results and all(r.passed for r in results) and free else 1


if __name__ == "__main__":
    raise SystemExit(main())
