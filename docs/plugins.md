# Writing a Fijera (formerly PyFiji) plugin

> **Namespace note (`v0.5.0`):** Starting in `v0.5.0`, packages can target `[project.entry-points."fijera.plugins"]` (recommended) or `"pyfiji.plugins"`, and plugin code may import from `fijera.api` / `fijera.ij1` or `pyfiji.api` / `pyfiji.ij1`. Directory plugins continue to use `pyfiji.config`.

Fijera runs third-party Python plugins out of the same `plugins/` folder ImageJ and Fiji use. A plugin is a **directory** with a **`pyfiji.config`** in it:

```
<imagej dir>/plugins/
    MyPlugin/
        pyfiji.config
        rows.py
        helper.py
```

Drop it in, start Fijera, and the rows the declaration names are on the menu bar. Nothing
is compiled, nothing is registered anywhere else, and there is no plugin API to learn
beyond this page.

This document is the contract. It is stable in the sense the rest of this page explains,
and the decision behind every rule here is
[ADR 0020](https://github.com/aseeber/Fijera/blob/main/docs/adr/0020-python-plugin-contract.md).

---

## 1. The declaration

`pyfiji.config` uses **ImageJ's `plugins.config` format**, unchanged. One row per line:

```
Menu>Submenu, "The Label", module.ClassName
```

* **`# comments`** are ignored, and so is any line shorter than three characters.
* **`"-"`** in place of a label adds a separator.
* **`"Label[K]"`** gives the row the accelerator `K`. An uppercase letter means the
  shortcut is shifted, exactly as in ImageJ.
* **`module.ClassName("an argument")`** passes that string to the row's `run`. One class
  can serve many rows this way — it is how ImageJ's own `Converter` serves nine.

The **label is used exactly as written**, between the quotes. No underscore is turned into
a space, no extension is stripped, nothing is trimmed. (Fiji does all three to a *script
file's name*, which is why `Examples/chess_.py` appears on its bar as `chess ` with a
trailing space. A declared label is not a file name, so none of that applies.)

### Where the row lands

Three forms, and they are ImageJ's three:

| The line starts with | Where the row goes |
| --- | --- |
| `Plugins>Name,` | `Plugins ▸ Name`, created if it does not exist |
| `"` — no menu path at all | `Plugins ▸ <your directory's name>` |
| anything else, e.g. `Image>Adjust,` | that menu path, created if it does not exist |

**Any menu is allowed**, including `File` and `Image`. That is not an oversight: it is what
`plugins.config` permits and what most of a real Fiji install actually does — 178 of one
install's 397 declaration lines name a menu other than `Plugins`.

A menu path is created if it is missing, so you do not have to know whether the submenu
already exists.

### Provenance

Put your licence, author and version in `#` comments at the top, the way most ImageJ
plugins do. Fijera never parses them — there is no key for any of it, deliberately — but
that is where a reader looks, and 86 of one install's 94 `plugins.config` files already do
it.

### What you need

Say what your plugin needs in a `# Requires:` comment. There is no key for it and Fijera
does not read it — the audience is the person installing your plugin:

```
# Requires: ImageJ 1.54p, TurboReg, h5py
```

That is a convention rather than an invention: **19 of one install's 94 `plugins.config`
files already carry a `Requires:` line**, and two of them name other plugins rather than a
host version — `panorama_` asks for `mpicbg.jar 0.5b panorama`, `Volume_Calculator` for
`Fiji, AnalyzeSkeleton, Skeletonize3D, ImageViewer`. Name whatever you need, in one list:
another plugin, a Python package, a version. Fijera draws no line between them because it
reads none of them.

**A version number here is not a promise Fijera makes back.** Seventeen of those nineteen
lines name ImageJ and a version, and Fijera does not read that number, does not gate the
load on it, and does not undertake to match it. There is no Fijera version for you to name
either — what a piece of ported code was written against belongs in that code's own
docstring, which is where this repository keeps it.

**Nothing you name changes what happens.** Your rows go on the bar whether or not what you
need is installed, and the failure arrives on the click, in the words of whatever was
missing — see [§4](#4-when-something-is-wrong). Fijera declining to show a plugin on the
strength of a claim in a file would mean refusing something Fiji would have run, and
declining to *read* the claim is what keeps that impossible rather than merely unwise.

---

## 2. The code

Each declared row names a **class** in one of your modules. The last dot separates the
module from the class:

```python
# rows.py
from . import helper


class Analyse:
    def run(self, arg):
        ...
```

* **Import your own modules relatively** — `from . import helper`, `from .util import x`.
  Your directory is a Python package, so this works and needs no `__init__.py`.
* **Your module names cannot collide with anything.** Fijera imports your directory under
  a private name of its own, so a module you call `utils` is yours alone — not Fijera's,
  not another plugin's.
* **Your modules are imported when a row is clicked**, not at startup. Fijera reads
  `pyfiji.config` as bytes and never executes anything to build the menu bar, which is why
  a startup with twenty plugins installed costs nothing and why a mistake in your code is
  reported when someone clicks rather than at launch.

### The one rule about the directory's name

**No dot in it.** `MyPlugin`, `my plugin` and `smFRET` are all fine; `MyPlugin-1.0.0` is
not, because Python reads the dot as a package boundary. Fijera says so in the log and
shows no rows for that directory, so the symptom is not mysterious — but it is easier to
just not use one. (Put the version in a `#` comment instead.)

### A filter instead of a command

If your class declares `setup(self, arg, imp)` as well as `run(self, ip)`, Fijera runs it
through ImageJ's `PlugInFilterRunner` rather than calling `run` directly — the same
distinction ImageJ draws between `PlugIn` and `PlugInFilter`. You do not declare which; the
methods decide.

---

## 3. What the host gives you

Import from `fijera.ij1` (a live alias over the canonical `pyfiji.ij1` transcription) for
direct ImageJ 1.54p primitives, from `fijera.api` for the display-free Pythonic facade
([§6](#6-pip-installable-plugins-entry_points-and-fijeraapi)), or from `ij` for Fiji/Jython
camelCase compatibility (`from ij import IJ, ImagePlus`; see
[the Scripting Guide](scripting.md)):

```python
from fijera.ij1.generic_dialog import GenericDialog
from fijera.ij1.ij import IJ
from fijera.ij1.image_plus import ImagePlus
```

**A name that transcribes an ImageJ name is one you can rely on.** `add_numeric_field`
*is* `addNumericField`; Fijera cannot rename it, because every name in `fijera.ij1` /
`pyfiji.ij1` cites
the ImageJ source it came from and a renamed method would break its own citation. So the
surface only ever grows, and it grows toward an API that has been fixed for twenty years.

That promise is against **ImageJ 1.54p**, not against Fijera's version number — Fijera's
version counts how much of ImageJ is built, so it would tell you nothing about
compatibility. A handful of names in those modules are Fijera's own inventions and are
*not* promised; they are listed in
[ADR 0020's #102 addendum](https://github.com/aseeber/Fijera/blob/main/docs/adr/0020-python-plugin-contract.md).

### Your dialog is yours

Build a `GenericDialog` in your `run`, the way every ImageJ plugin does. `pyfiji.config`
declares menu rows and nothing else — no parameters, no types, no validation.

One thing worth knowing: `GenericDialog`'s macro keys are derived from your labels by
cutting at the first space, so `Spot threshold:` and `Spot sigma:` both key on `spot` and
get uniquified positionally. ImageJ's own fix works here: write `Spot_threshold:` and the
key is `spot_threshold` while the displayed label is byte-identical, because the underscore
is replaced with a space for display only.

Do **not** pass `measure=` to `GenericDialog`. The host installs the text measurer; passing
your own lays the dialog out in a font the application is not using, silently.

### Your thread, and what happens if you crash

Your row is an ordinary registered command, so a click gives you everything ImageJ gives its
own commands:

* you run on a **worker thread**, so the window stays live;
* `IJ.show_status(...)` and `IJ.show_progress(...)` work, unmarshalled, from that thread;
* `IJ.escape_pressed()` is reset before you start, and is yours to poll — **nothing
  interrupts you if you don't**, exactly as in ImageJ;
* if you raise, the status line is cleared, the progress bar is driven to full, the current
  image is unlocked and your traceback goes to the log. You get ImageJ's own recovery for
  free, which matters most if you die halfway through a loop.

Nothing stops a plugin that never returns. ImageJ does not either, and Python cannot kill a
thread at all. The rest of the application stays usable; what a hung plugin leaves behind is
a stale status line, a part-drawn progress bar and a locked image.

### Running without a display

There is no headless mode and no key to declare one, but there **is** a display-free run,
and it is ImageJ's own mechanism rather than a Fijera feature:

```python
from fijera.ij1 import executer, macro

macro.batch_mode = True                     # ImagePlus.show() registers, opens no window
macro.set_options("spot=7 ")                # GenericDialog reads its fields from this
executer.run("Your Row")                    # the synchronous door — see below
```

(`executer.run` is ImageJ's own `IJ.run` — it does not return until the command has
finished. A click takes the other door and threads.)

Both flags are per-thread in the same way ImageJ's are, so a display-free run has to go
through **`executer.run(label)`** and not through a click: a click hands the work to a worker
thread that has no options set. A click has a display anyway.

---

## 4. When something is wrong

| What you did | What happens |
| --- | --- |
| declared a class that is not there | the row appears; clicking it says `Plugin or class not found: "rows.Whatever"` |
| your module raises while importing | the row appears; clicking it logs your traceback |
| you import something that is not installed | the row appears; clicking it logs `ModuleNotFoundError: No module named 'h5py'` — the name you asked for, not Fijera's |
| declared a label some other row already has | your row is not added, and the log says which label collided |
| put `pyfiji.config` in `plugins/` itself | ignored, with a log line — one declaration per plugin, inside the plugin |
| put it two directories deep | not found; Fijera looks exactly one level under `plugins/` |
| dot in the directory name | no rows, with a log line saying why |

The first three only surface on the click, and that is a consequence of Fijera never
executing your code to build a menu. The last four are reported at startup, because they
produce no row and there would be nothing to click.

**A missing dependency is a missing import and nothing more special than that.** It is not
dressed up as `Plugin or class not found`, which means the class you declared was absent —
your `import h5py` failing says so in `h5py`'s own words, so the message names the gap
rather than the row.

**Nothing you declare can replace an existing row.** Plugins are read after everything else,
so if your label is already taken, the existing row keeps it.

---

## 5. A complete example

`plugins/Blobs/pyfiji.config`:

```
# Blobs — © 2026 Somebody. MIT.
# Author: somebody@example.org
# Version: 1.2
# Requires: ImageJ 1.54p, numpy
Plugins>Blobs, "Count Blobs...", count.CountBlobs
Plugins>Blobs, "-"
Image>Adjust, "Blob Threshold...", count.CountBlobs("threshold")
```

`plugins/Blobs/count.py`:

```python
from fijera.ij1.generic_dialog import GenericDialog
from fijera.ij1.ij import IJ
from fijera.ij1.window_manager import WindowManager

from . import scoring


class CountBlobs:
    def run(self, arg):
        imp = WindowManager.current_image
        if imp is None:
            IJ.error("Count Blobs", "No image open.")
            return
        dialog = GenericDialog("Count Blobs")
        dialog.add_numeric_field("Min_size:", 20, 0)
        dialog.show_dialog()
        if dialog.was_canceled:                 # a property, not a call
            return
        minimum = dialog.get_next_number()
        IJ.show_status("Counting...")
        count = scoring.count(imp, minimum, threshold_only=(arg == "threshold"))
        IJ.show_status(f"{count} blobs")
```

Three rows, one class, two modules, no registration and no build step. The `Requires:` line
says `numpy` because `scoring` imports it; Fijera does not read that line, and if `numpy`
were absent the rows would still appear and the click would say so in `numpy`'s words.

---

## 6. `pip`-installable plugins (`entry_points`) and `fijera.api`

Alongside `<imagej dir>/plugins/` directories, Fijera discovers installed Python packages
that declare entry points in the **`fijera.plugins`** group (legacy **`pyfiji.plugins`**
remains supported; see
[ADR 0023](https://github.com/aseeber/Fijera/blob/main/docs/adr/0023-layer-b-extensions.md)). Users install your package with `pip install`
and its menu rows appear on the bar and in `IJ.run` / macros automatically.

### Declaring an entry point in `pyproject.toml`

```toml
[project.entry-points."fijera.plugins"]
blobs = "my_blobs_pkg.plugin:get_plugins"
```

An entry point in `fijera.plugins` (or `pyfiji.plugins`) may supply any of three payload shapes:

1. **Command descriptors** (a dict, a `(menu, label, command[, arg])` tuple, a list of
   descriptors, or a zero-argument callable returning them):

   ```python
   # my_blobs_pkg/plugin.py
   from fijera.api import active_image, to_numpy


   class InvertCurrent:
       def run(self, arg):
           imp = active_image()
           if imp is None:
               return
           arr = to_numpy(imp)           # zero-copy NumPy view
           arr[...] = 255 - arr


   def get_plugins():
       return [
           {
               "menu": "Plugins>Blobs",
               "label": "Invert Current[I]",
               "command": InvertCurrent,
               "arg": "",
           },
       ]
   ```

   `command` can be a `PlugIn` class (`run(self, arg)`), a `PlugInFilter` class
   (`setup(self, arg, imp)` + `run(self, ip)`), an instance of either, a plain callable
   (`fn(arg)` or `fn()`), or a dotted `"package.module.ClassName"` import string.
2. **A `pyfiji.config` text string or plugin directory `Path`**, parsed with the exact same
   rules as [§1](#1-the-declaration).
3. **A `register_pyfiji_plugin(menus)` hook** (either an entry point named
   `register_pyfiji_plugin` or a module exposing `def register_pyfiji_plugin(menus): ...`),
   which receives `menus` when the GUI builds the menu bar and `None` in headless `--batch`
   runs.

### The public Python API (`fijera.api`)

Plugins and scripts that want a stable, Pythonic interface over ImageJ objects can import
`fijera.api` (legacy alias: `pyfiji.api`; [ADR 0023](https://github.com/aseeber/Fijera/blob/main/docs/adr/0023-layer-b-extensions.md),
[#102](https://github.com/aseeber/Fijera/issues/102)):

| Function | Purpose |
| --- | --- |
| `to_numpy(imp, *, copy=False, hyperstack=False, slice_index=None)` | Zero-copy NumPy view of `ImagePlus` pixels: `(H, W)` single slice, `(N, H, W)` stack, `(T, Z, C, H, W)` when `hyperstack=True`, `(..., 3)` `uint8` for RGB. |
| `from_numpy(arr, title="Untitled", *, rgb=False, calibration=None, show=False)` | Wrap `uint8`, `uint16`, `float32` (and convert `float64`, `int32`, `bool`, or `rgb=True` `(..., 3)` arrays) into an `ImagePlus`. |
| `get_calibration(imp)` / `set_calibration(imp, ...)` | Inspect or update physical pixel/time calibration (`pixel_width`, `pixel_height`, `pixel_depth`, `frame_interval`, `unit`, `time_unit`) and `channel_names`. |
| `roi_to_mask(roi, shape)` / `mask_to_roi(mask)` | Convert between ImageJ `Roi` objects (`RECTANGLE`, `OVAL`, `POLYGON`, `COMPOSITE` / `ShapeRoi`, `POINT`, `LINE`) and 2D boolean `(H, W)` masks. |
| `labels_to_rois(labels, *, add_to_manager=False)` / `rois_to_labels(rois, shape)` | Convert between 2D integer segmentation label maps (`0` = background) and lists of `Roi` objects. |
| `show_overlay(imp, rois_or_labels, *, color=(255, 255, 0), stroke_width=1.0, clear=False)` | Non-destructively style and attach `Roi`s or a 2D integer label array onto `imp.overlay` and refresh the view without calling `.show()`. |
| `results_to_dicts(rt=None)` / `dicts_to_results(rows, title="Results", show=False)` | Convert between `ResultsTable` and `list[dict]`. |
| `to_dataframe(rt=None)` / `from_dataframe(df, *, title="Results")` | Lazy optional `pandas.DataFrame` <-> `ResultsTable` bridge. |
| `to_napari_layer(imp, *, hyperstack=False)` / `from_napari_layer(data, metadata=None, *, title=None)` | Zero-dependency Napari `(data, kwargs, "image")` layer-data tuple bridge preserving scale, channels, and contrast limits. |
| `to_xarray(imp, *, hyperstack=True)` / `from_xarray(da, *, title=None)` | Lazy optional `xarray.DataArray` bridge with calibrated `T/Z/C/Y/X` coordinates. |
| `active_image()` / `open_image(path, *, virtual=False)` / `run(command, options="", imp=None)` | Session helpers for the current image, eager or O(1)-RAM virtual file opening, and synchronous command execution. |
| `save_ome_tiff(imp, path, ...)` / `save_ome_zarr(imp, path, ...)` | Calibrated 2D/3D/5D OME-TIFF and OME-NGFF v0.4 & v0.5 (including sharding) `.ome.zarr` export. |
| `batch_process(input_dir, *, macro_path=None, eval_code=None, script_path=None, ...)` | Headless folder batch execution for `.ijm` macros, `--eval` snippets, and `.py` scripts. |
| `list_samples()` / `sample_image(name, *, show=False)` | Deterministic, zero-network synthetic bioimaging datasets (`blobs`, `nuclei`, `cells_2ch`, `zstack_beads`, `timelapse_spots`). |
| `session_info()` / `export_report(path, *, images=None, extra=None)` | QUAREP-LiMi-aligned session, dependency, citation, and image metadata JSON reporting. |

For full examples and CLI usage, see [the Python API guide](python-api.md). Reference `entry_points` + `pyfiji.config` plugins live under [`examples/plugins/`](https://github.com/aseeber/Fijera/tree/main/examples/plugins), including `ome_io` (`Open Virtual TIFF / OME-TIFF...`, `Save as OME-TIFF...`, and `Save as OME-Zarr...`) and [`examples/plugins/bioimaging_suite/`](https://github.com/aseeber/Fijera/blob/main/examples/plugins/bioimaging_suite/README.md) (`Plugins > Fijera Bioimaging`, exposing 8 optional Layer-B workflows — RL-TV/Wiener deconvolution, colocalization & Costes, 3D segmentation & morphology, LAP tracking, stain deconvolution & H-score, 2D grid stitching & registration, trainable pixel classifier, and declarative pipeline runner — via `GenericDialog` and macro options while keeping bare installs at `invented == 0`).
