# PyFiji

A pure-Python reimplementation of [ImageJ 1.x](https://imagej.net/ij/) / Fiji with a PySide6
desktop GUI, macro engine, Python scripting, and Fiji-style `ij` compatibility package — built to
be **pixel-identical** to a specific running Fiji rather than merely similar to it.

No JVM. PyFiji is Python and Qt: it does not embed, bridge to, or shell out to Java, and it does
not use `pyimagej`, `scyjava`, or Bio-Formats. Where it reproduces ij1 behaviour it does so by
transcription from ImageJ 1.54p source, and where it reproduces ij1 *pixels* it does so against
measurements committed to this repository.

## What it is for

The fidelity target is a **running** Fiji at `C:\Utility\Fiji.app` — Fiji 2.14.0 with ij1 1.54p, on
Windows. "Identical" here means measured: menu geometry compared rect for rect, labels asserted
byte for byte, and converted or filtered image planes compared by digest against the same operation
performed in Fiji on the same input.

Where a command, option, or branch is not yet built, PyFiji refuses loudly with `NotTranscribed`
rather than silently succeeding with an approximation. See
[What is still unbuilt](#what-is-still-unbuilt) and [`docs/unbuilt-inventory.md`](docs/unbuilt-inventory.md).

## Installation & packaging

Python 3.10 or newer is required. Install in editable mode (or as a regular wheel):

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e .
```

Optional extras:

- **LZW-compressed TIFF support** (`imagecodecs`):
  ```bash
  .venv/Scripts/python.exe -m pip install -e ".[codecs]"
  ```
- **Development tests** (`pytest`): `pip install -e ".[dev]"`
- **One-folder packaging** (`pyinstaller`): `pip install -e ".[packaging]"`

Runtime dependencies are `PySide6-Essentials` (deliberately not the `PySide6` metapackage, which
pulls in 437 MB of unused add-ons including Chromium — see
[ADR 0004](docs/adr/0004-lgpl-compliance.md)), `numpy`, `tifffile`, `Pillow`, and `simplejpeg`.

Most repository tooling needs the venv's interpreter specifically so Qt and PyFiji's dependencies
resolve cleanly. For building wheels and standalone Windows one-folder distributions (`dist/pyfiji/`),
see [`packaging/README.md`](packaging/README.md).

## Running PyFiji

### Desktop GUI

Launch the main window with `python -m pyfiji` (or the installed `pyfiji` console script):

```bash
.venv/Scripts/python.exe -m pyfiji
```

Startup options:

- `--open FILE` — open a TIFF or PGM image on startup
- `--demo` — open a synthetic 2048x2048 16-bit image with a sample ROI
- `--no-prefs` — ignore `IJ_Prefs.txt` / `PyFiji_Prefs.txt` and run on ij1's defaults
- `--ijpath DIR` — point PyFiji at an ImageJ directory for plugins, macros, preferences, and
  `IJ.getDirectory("imagej")` (try `--ijpath docs/wayfinder/ij-fixture` with no Fiji installed)

### Headless CLI & scripts

Run macros, Python scripts, or commands from the command line:

```bash
.venv/Scripts/python.exe -m pyfiji --batch SCRIPT [ARG]   # run headless in batch mode and exit
.venv/Scripts/python.exe -m pyfiji --macro SCRIPT [ARG]   # run after GUI startup
.venv/Scripts/python.exe -m pyfiji --eval CODE            # evaluate a macro string and print return value
.venv/Scripts/python.exe -m pyfiji --run COMMAND          # run a menu command
```

`--eval` and `--run` can also be combined with `--batch` to execute headlessly and exit without
opening Qt windows.

## Python scripting

PyFiji supports two Python APIs for automating image processing and measurements:

1. **Fiji-style (`ij` compatibility package)** — camelCase facades (`IJ`, `ImagePlus`, `Prefs`,
   `WindowManager`, and submodules `ij.gui`, `ij.io`, `ij.measure`, `ij.plugin`) delegating directly
   to `pyfiji.ij1`:

   ```python
   from ij import IJ

   imp = IJ.getImage()
   IJ.run(imp, "Gaussian Blur...", "sigma=2")
   ```

2. **Native `pyfiji.ij1` (`snake_case`)** — direct access to the transcribed modules:

   ```python
   from pyfiji.ij1 import executer
   from pyfiji.ij1.ij import IJ

   imp = IJ.get_image()
   executer.run_with_options("Gaussian Blur...", "sigma=2", imp=imp)
   ```

You can run `.py` scripts in three ways:

- From the GUI menu: **`Plugins > Macros > Run...`**
- From the built-in Editor: **`File > Open...`** on a `.py` file, then click the **`Run`** button
- From the CLI: `python -m pyfiji --batch script.py [ARG]` (or `--macro script.py [ARG]` with the GUI)

## Workflow acceptance suite

End-to-end user tasks are graded by the 10-workflow acceptance suite in `workflows/`:

```bash
.venv/Scripts/python.exe workflows/run.py
```

You can also run individual workflows by number (for example, `python workflows/run.py 8 10`).

At this release, the suite passes **247/249 graded steps (99%)**, with **Workflows 2–8 and 10 at
100%** (covering region measurements, stacks, colour and channels, calibration/annotation/export,
types and maths, batch macros and 75 language probes, Python scripts, and interactive tools).

## What is still unbuilt

PyFiji is honest about gaps: any unbuilt command, branch, or plugin raises `NotTranscribed` naming
the missing ImageJ method or mechanism rather than silently succeeding or returning a guess.

- See [`docs/unbuilt-inventory.md`](docs/unbuilt-inventory.md) for the inventory of menu items and
  methods still refusing by name, as well as deliberate non-goals (such as Fiji-specific Java/JS/BSH
  script engines and undeclared Jython plugins).
- Query the live menu surface and remaining command backlog directly from the tree:

  ```bash
  .venv/Scripts/python.exe tools/command_survey.py --pane pyfiji
  .venv/Scripts/python.exe tools/command_survey.py --pane backlog
  ```

Read counts off the tools rather than prose whenever checking a live tree, as numbers in prose go
stale when commands land.

## How it is built

Every claim about Fiji's behaviour in this repository is supposed to be a *reading* — something a
command re-derives — rather than an unverified sentence:

- **`docs/wayfinder/`** holds committed measurements: menu inventories, command effects, geometry,
  and image digests. These are the references the tests assert against.
- **`docs/adr/`** holds architecture decision records, including corrections recorded in place.
- **`tools/`** holds the verification instruments. Most take `--check` and grade some property of
  the tree. List them with:

  ```bash
  .venv/Scripts/python.exe tools/check_sweep.py
  ```

Two ratchets ask two different questions — `check_sweep.py --check` asks whether every tool's
`--check` runs and reports what its tool declared, and `check_clauses.py --check` asks whether a
test can tell each clause from being deleted.

The test suite runs on the native Qt platform rather than offscreen, because the offscreen plugin
ships no font database on Windows and font-dependent measurements would be meaningless without one.
Nothing is shown on screen: widgets are constructed and never `.show()`n during tests.

```bash
.venv/Scripts/python.exe -m pytest -q
```

## Where to start reading

- **`CONTEXT.md`** — the working corpus, an index of cautions written after actual incidents and
  referenced by ordinal across the tree (meant to be searched, not read end to end).
- **`docs/adr/0001-fidelity-target.md`** — what "identical" is taken to mean here.
- **`docs/adr/0008-command-layer.md`** — how a menu row is wired.
- **`docs/agents/measuring.md`** — required reading before taking any new measurement against the
  reference install.

## Licence

PyFiji itself is licensed under the **MIT License** — see [`LICENSE`](LICENSE).

Third-party notices and full texts ship in [`licenses/`](licenses/):

- [`licenses/NOTICE.md`](licenses/NOTICE.md) — third-party copyright and compliance notices
- [`licenses/LGPL-3.0.txt`](licenses/LGPL-3.0.txt) and [`licenses/GPL-3.0.txt`](licenses/GPL-3.0.txt)
  — PyFiji uses Qt via `PySide6-Essentials` under **LGPLv3** (see
  [ADR 0004](docs/adr/0004-lgpl-compliance.md)). Qt's shared libraries must remain replaceable by the
  user, which is why standalone distributions ship as a one-folder bundle rather than a single frozen
  executable.

ImageJ 1.x itself is in the public domain, which is what makes transcription from its source
possible. Fiji's wider plugin set is not uniformly public domain, and PyFiji targets ij1's own
classes rather than third-party Fiji plugins.

## Contributing

There is no formal external contribution process yet. The GitHub issue tracker is used as an
internal working queue.
