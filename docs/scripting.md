# Fijera Scripting Guide — `.ijm` Macros, `ij.*` Python Scripts & NumPy

> **Namespace note:** the public package is **Fijera** (`pip install fijera`,
> `from fijera import api`, `fijera` CLI). Legacy `pyfiji.*` imports and the `pyfiji` CLI keep
> working identically. Fiji compatibility scripts import from `ij.*`, never from
> `fijera.*` or `pyfiji.*`.

Fijera exposes **three scripting surfaces**, and they interoperate inside a single script:

| # | Surface | You write | Entry point |
| --- | --- | --- | --- |
| 1 | ImageJ 1.x macro language | `.ijm` macros | `fijera --batch macro.ijm`, `--eval`, `--macro`, `--batch-folder` |
| 2 | Fiji-style Python | `from ij import IJ, ImagePlus, ...` | `fijera --batch script.py`, `Plugins > Scripting > Script Editor` (`Editor`), `api.run_fiji_python` |
| 3 | Native Pythonic NumPy | `from fijera import api` | any Python interpreter, no display required |

All three run **display-free** — no Qt window, no JVM, no `Fiji.app` installation.

**Which to pick:** write new Python against `fijera.api` (surface 3) — it is the Pythonic,
NumPy-native, documented-for-the-long-term surface — and keep `.ijm` macros and `ij.*` scripts
for what they are best at, running existing Fiji code with zero rewriting.

---

## 1. ImageJ `.ijm` Macros

Fijera transcribes the ImageJ 1.x macro interpreter (`ij.macro`), so recorded macros run
unchanged. [`benchmarks/macro_corpus.py`](https://github.com/aseeber/Fijera/blob/main/benchmarks/macro_corpus.py) runs an in-repo
regression corpus of realistic bioimaging macros at **240/240 passing**, display-free and
offline. (All 240 were authored in this repository; 14 of them are additionally parity-checked
against unmodified headless `ij-1.54p.jar` — see [`validation.md`](validation.md).)

Before running someone else's macro, ask Fijera what it would refuse:

```bash
fijera --doctor segment_nuclei.ijm
```

`fijera --doctor` statically scans the macro for every `run(...)`, `open(...)`, `eval(...)`,
and `Ext.*(...)` call that would raise `NotTranscribed` or require an uninstalled optional
format reader, so compatibility gaps surface in a second rather than halfway through a batch
run. (Use `fijera --info` to report Python/Fijera versions and installed optional extras such
as `gui`, `codecs`, `formats`, `fast`, and `science`.)

```ijm
// segment_nuclei.ijm
run("Blobs (25K)");
setAutoThreshold("Default");
run("Convert to Mask");
run("Set Measurements...", "area mean redirect=None decimal=3");
run("Analyze Particles...", "size=20-Infinity display clear");
print("particles=" + nResults);
```

```bash
# One macro, headless
fijera --no-prefs --batch segment_nuclei.ijm "optional_argument"

# An inline expression
fijera --no-prefs --batch --eval 'run("Blobs (25K)"); getStatistics(area, mean); print(mean);'

# A whole folder of files through one macro (with optional combined ResultsTable CSV)
fijera --batch-folder ./raw --macro segment_nuclei.ijm --pattern "*.ome.tif,*.tif" \
       --out-dir ./out --results-csv ./out/results.csv --recursive --virtual --json

# Launch the GUI and run a macro immediately after startup
fijera --open sample.tif --macro segment_nuclei.ijm
```

Inside a macro, `getArgument()` returns the string passed after the script path. The macro
`Recorder` (`Plugins > Macros > Record...`) writes the same dialect Fijera executes, and
`api.macro_to_python(...)` translates a recorded macro into `fijera.api` Python.

---

## 2. Fiji-Style Python Scripts (`from ij import ...`)

`src/ij/` is a compatibility surface: Java-style **camelCase** facades over the canonical
`pyfiji.ij1` transcription, so Fiji Jython scripts port across with their import lines intact.
[`benchmarks/python_script_corpus.py`](https://github.com/aseeber/Fijera/blob/main/benchmarks/python_script_corpus.py) runs **50/50**
self-contained Fiji-style scripts, each asserting exact pixel, metric, and table values.

### The complete `ij.*` surface

| Module | Exports |
| --- | --- |
| `ij` | `IJ`, `ImagePlus`, `ImageStack`, `CompositeImage`, `VirtualStack`, `WindowManager`, `Prefs` |
| `ij.process` | `ImageProcessor`, `ByteProcessor`, `ShortProcessor`, `FloatProcessor`, `ColorProcessor`, `ImageConverter`, `ImageStatistics`, `StackConverter`, `StackProcessor`, `StackStatistics`, `AutoThresholder`, `Blitter`, `FloodFiller`, `LUT`, `wrap_processor` |
| `ij.gui` | `Roi`, `OvalRoi`, `PolygonRoi`, `ShapeRoi`, `PointRoi`, `Line`, `Arrow`, `TextRoi`, `Overlay`, `Plot`, `ProfilePlot`, `Wand`, `Rectangle`, `FloatRectangle`, `Polygon`, `FloatPolygon`, `Toolbar`, `GenericDialog`, `NonBlockingGenericDialog`, `WaitForUserDialog` |
| `ij.io` | `Opener`, `FileInfo`, `FileSaver`, `OpenDialog`, `SaveDialog`, `DirectoryChooser`, `RoiDecoder`, `RoiEncoder` |
| `ij.measure` | `ResultsTable`, `Calibration`, `CurveFitter`, `Measurements` |
| `ij.plugin` | `ZProjector`, `ChannelSplitter`, `RGBStackMerge`, `Duplicator`, `ImageCalculator`, `Concatenator`, `ContrastEnhancer`, `Filters3D`, `GaussianBlur3D`, `HyperStackConverter`, `LutLoader`, `MontageMaker`, `FolderOpener`, `Scaler`, `Slicer`, `StackCombiner`, `SubstackMaker`, `Thresholder`, `PlugIn` |
| `ij.plugin.filter` | `GaussianBlur`, `RankFilters`, `BackgroundSubtracter`, `Binary`, `Convolver`, `Filler`, `Filters`, `MaximumFinder`, `EDM`, `ParticleAnalyzer`, `Analyzer`, `Measurements`, `Rotator`, `ThresholdToSelection`, `Translator`, `PlugInFilter`, `wrap_plane` |
| `ij.plugin.frame` | `RoiManager` |
| `ij.text` | `TextPanel`, `TextWindow` |

Read the live list rather than this table whenever it matters:

```python
import ij, ij.process, ij.gui, ij.io, ij.measure, ij.plugin, ij.plugin.filter, ij.plugin.frame, ij.text

for module in (ij, ij.process, ij.gui, ij.io, ij.measure,
               ij.plugin, ij.plugin.filter, ij.plugin.frame, ij.text):
    print(module.__name__, module.__all__)
```

### A script

```python
# zproject_and_measure.py — runs under `fijera --batch zproject_and_measure.py`
import numpy as np
from ij import IJ, ImagePlus, ImageStack
from ij.measure import ResultsTable
from ij.plugin import ZProjector
from ij.plugin.filter import GaussianBlur
from ij.process import ByteProcessor

stack = ImageStack(64, 64)
for i in range(3):
    ip = ByteProcessor(64, 64)
    ip.setColor(40 * (i + 1))
    ip.fillRect(8, 8, 16, 16)
    stack.addSlice("s%d" % (i + 1), ip)

imp = ImagePlus("stack", np.zeros((64, 64), dtype=np.uint8))
imp.setStack(stack)                       # imp.getStackSize() == 3
proj = ZProjector.run(imp, "max")         # proj.getProcessor().getPixel(10, 10) == 120

bp = ByteProcessor(32, 32)
bp.setColor(255)
bp.fillRect(12, 12, 8, 8)
GaussianBlur().blurGaussian(bp, 2.0)      # bp.getPixel(16, 16) == 230, bp.getPixel(0, 0) == 0

rt = ResultsTable()
rt.incrementCounter()
rt.addValue("Mean", 12.5)                 # rt.getCounter() == 1, rt.getValue("Mean", 0) == 12.5
IJ.log("done")
```

Run it headlessly, or open it in the built-in editor and press `Run`:

```bash
fijera --no-prefs --batch zproject_and_measure.py "optional_argument"
```

```python
from fijera import api

result = api.run_fiji_python(
    "#@ int(value=3) scale\n#@output doubled\ndoubled = scale * 2\n"
)
```

Notes that save time:

- `getArgument()` is injected into the script namespace, exactly as in Fiji.
- `#@ <type> <name>` SciJava script parameters and `#@output` are honoured by
  `api.run_fiji_python`.
- Constructors take NumPy arrays where Fiji takes Java arrays: `ShortProcessor(16, 16, arr)`,
  `stack.addSlice("s", np.full((8, 8), 20, dtype=np.uint8))`.
- Anything ImageJ 1.x has that is not transcribed raises `NotTranscribed` naming the missing
  method — see [`unbuilt-inventory.md`](unbuilt-inventory.md).
- `api.run_fiji_python` provides scoped `java.awt.Color` and `java.io.File` shims for common
  Jython idioms; other Jython-only constructs (`javax.swing.*`, `jarray`, `JOptionPane`) have
  no counterpart — port them to Python stdlib, NumPy, and `GenericDialog`.

---

## 3. Native Pythonic NumPy (`from fijera import api`)

`fijera.api` (= `pyfiji.api`) is the native surface: snake_case, zero-copy NumPy, no wrappers.
Its full reference lives in [`python-api.md`](python-api.md).

```python
import numpy as np
from fijera import api

imp = api.open_image("timelapse.ome.tif", virtual=True)   # O(1) RAM
arr = api.to_numpy(imp)                                   # zero-copy view
bright = np.count_nonzero(arr > 128)

api.run("Gaussian Blur...", "sigma=1.5", imp=imp)
rois = api.labels_to_rois(labels)
api.save_ome_zarr(imp, "out.ome.zarr", levels=3)
```

---

## 4. Mixing the Surfaces in One Script

The two Python surfaces sit on the same pixel buffers, so you can measure with `ij.*` and
compute with NumPy without copying.

```python
import numpy as np
from fijera import api
from ij import IJ, ImagePlus

# ij.* -> NumPy: every processor hands back a zero-copy view via toNumpy()
imp = IJ.createImage("demo", "8-bit black", 64, 64, 1)
ip = imp.getProcessor()
ip.setColor(255)
ip.fillOval(16, 16, 32, 32)
arr = ip.toNumpy()                        # (64, 64) uint8, shares memory with the image
arr[arr > 0] = 200                        # imp.getProcessor().getPixel(32, 32) == 200

# fijera.api -> ij.*: wrap an api ImagePlus to get the camelCase facade
cube = np.zeros((4, 32, 32), dtype=np.uint16)
cube[2, 8:16, 8:16] = 1000
inner = api.from_numpy(cube, title="from numpy")   # api.to_numpy(inner) shares memory with cube
wrapped = ImagePlus(inner)                         # getStackSize() == 4, getBitDepth() == 16
wrapped.setSlice(3)                                # getProcessor().getPixel(10, 10) == 1000
```

`.ijm` macros join in from either side: `api.run(...)` executes a registered menu command with
macro options, `api.register_python_extensions({...})` exposes Python callables to macros as
`Ext.*`, and `api.macro_to_python(...)` turns a recorded macro into `fijera.api` code.

---

## 5. Plugins & Further Reading

- [`api-reference.md`](api-reference.md) — complete signature reference for all 241 `fijera.api` exports.
- [`cookbook.md`](cookbook.md) — seven runnable display-free bioimaging scripts under `examples/workflows/`.
- [`cli-reference.md`](cli-reference.md) — complete CLI flag reference (including `--cite`, `--doctor`, `--batch-folder`, `--pipeline`).
- [`python-api.md`](python-api.md) — the `fijera.api` / `fijera.ext` narrative guide and headless workflows.
- [`plugins.md`](plugins.md) — packaging a script as a menu-installed plugin
  (`pyfiji.config` directories or the `fijera.plugins` entry-point group).
- [`unbuilt-inventory.md`](unbuilt-inventory.md) — what still refuses, and how to list it live.
- [`validation.md`](validation.md) — how Fijera's numbers are checked against ImageJ 1.54p.
