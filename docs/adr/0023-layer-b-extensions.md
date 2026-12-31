---
status: accepted
date: 2026-11-22
deciders: aseeber
supersedes:
superseded-by:
---

# 23. Layer-B extensions (`pyfiji.ext`), the public Python API (`pyfiji.api`), and `entry_points` GUI plugins

## Context

PyFiji's core (`src/pyfiji/ij1/`) is a strict transcription of public-domain ImageJ 1.54p
measured against a running Fiji ([ADR 0001](0001-fidelity-target.md),
[ADR 0005](0005-fiji-window-target.md), [ADR 0017](0017-menu-row-sources.md)). Every module
in `pyfiji.ij1` cites its ImageJ source lines, refuses unbuilt paths explicitly
([ADR 0018](0018-refusal-classes.md)), and keeps `invented == 0` in the command survey so that
every menu row on a bare install matches Fiji's menu bar.

That strict discipline is essential for ImageJ 1.x fidelity, but three real bioimaging needs
sit outside ImageJ 1.54p's own public-domain Java tree:

1. **`pip`-discoverable third-party Python plugins.** [ADR 0020](0020-python-plugin-contract.md)
   defined directory plugins under `<imagej dir>/plugins/<Name>/pyfiji.config`. In modern
   Python bioimaging ecosystems, authors distribute packages via `pip` / wheels and declare
   plugins via standard `importlib.metadata` entry points rather than asking users to copy
   directories into an ImageJ folder.
2. **A stable public Python API (`pyfiji.api`, resolving [#102](https://github.com/aseeber/PyFiji/issues/102)).**
   ADR 0020's #82 and #100 addenda left open which Python APIs scripts and third-party
   plugins can depend on without coupling to internal `pyfiji.ij1` layout details (such as
   `ArrayPlanes`, packed `uint32` RGB buffers, sparse `ResultsTable` columns, or `Roi`
   rasterisation helpers).
3. **Python-native bioimaging extensions beyond stock ij1** — such as cleanroom
   Fiji-compatible auto-thresholding methods and proprietary microscope file-format readers
   backed by permissive Python libraries — that users want available directly in the GUI,
   macros, and Python scripts without polluting `pyfiji.ij1` or violating GPL boundaries.

## Decision

### 1. Two-layer architecture

PyFiji is structured into two explicit layers with a strict **one-way dependency boundary**:

| Layer | Packages | Provenance | Responsibility |
| --- | --- | --- | --- |
| **Layer A** | `pyfiji.ij1` | `TRANSCRIPTION` (plus ADR 0015's six cited `NOT A TRANSCRIPTION` runtime stand-ins) | Strict public-domain ImageJ 1.54p transcription, measured parity, `invented == 0`. |
| **Layer B** | `pyfiji.ext`, `pyfiji.api` | `NOT A TRANSCRIPTION` | Python-native bioimaging extensions, `entry_points` plugin loader, and stable NumPy/Python facade usable in the GUI, macros, and scripts. |

**One-way import rule:** `src/pyfiji/ij1/` MUST NEVER import `pyfiji.ext` or `pyfiji.api`.
Layer B imports from `pyfiji.ij1` (never the reverse) and registers commands/hooks through
`pyfiji.ij1`'s existing seams (`executer.register`, `menus.add_plug_in_item`, `opener` hooks,
etc.) when `ext.install(menus=...)` runs.

**Provenance rule:** Every `.py` module in `src/pyfiji/ext/` and `src/pyfiji/api.py` opens
line 1 of its module docstring with `NOT A TRANSCRIPTION — ...` (with an em dash ` — `),
satisfying `tests/test_provenance.py`.

**Zero invented rows on a bare install:** On a bare install with no third-party
`entry_points` plugins installed, `ext.install(menus)` MUST add zero invented menu rows
(`invented == 0`). Built-in Layer-B submodules that extend existing Fiji commands or readers
only plug into existing seams or commands and never invent unmeasured menu rows on a bare
install.

### 2. Cleanroom Non-GPL Policy

Layer B **NEVER** transcribes, translates, or copies source code from GPL, LGPL-only-modified,
or academically restricted Fiji/SciJava Java plugins (such as Bio-Formats, Fiji's GPL
`Auto_Threshold` Java source, or GPL-licensed Fiji plugins).

Every Layer-B capability MUST be built by one of two sanctioned routes:

1. **Cleanroom implementation from published mathematics:** implement the algorithm directly
   from peer-reviewed literature / public mathematical definitions (e.g., Otsu 1979,
   Kapur–Sahoo–Wong 1985, Li & Lee 1993, Yen et al. 1995, Sauvola & Pietikäinen 2000),
   verified against mathematical invariants and published test cases.
2. **Wrapping permissive Python libraries:** delegate to MIT-, BSD-, Apache-2.0-, or
   public-domain-licensed Python packages (such as `numpy`, `scipy`, `tifffile`,
   `scikit-image`, or permissive format readers).

### 3. Extension lifecycle (`pyfiji.ext.install`)

`pyfiji.ext.install(menus=None) -> list[str]` is the single entry point for installing
Layer-B extensions:

* **Display-free when `menus is None`:** safe to call without Qt imported (used by
  `python -m pyfiji --batch`, `workflows/run.py`, and headless Python scripts). Commands are
  still registered into `executer.COMMANDS` so `executer.run`, `executer.run_with_options`,
  `pyfiji.api.run`, and macros can invoke them.
* **GUI placement:** `MainWindow._build_menus()` calls `ext.install(menus)` immediately
  after `plugins.install(menus)` and immediately before `set_menu_bar()` /
  `executer.register_menu_rows()`. Like directory plugins (ADR 0020 §5), Layer-B commands
  register into `executer.COMMANDS` ahead of `register_menu_rows()`, so its
  `if label in COMMANDS: continue` guard leaves them live and clickable.
* **Idempotent:** calling `ext.install(menus)` repeatedly on the same menu bar (or calling
  `ext.install(None)` followed by `ext.install(menus)`) never duplicates menu rows and never
  overwrites existing host commands (*first writer wins*).
* **Optional built-in submodules:** `ext.install(menus)` defensively imports and installs
  optional built-in Layer-B submodules (`auto_threshold`, `readers`) via `ImportError`-guarded
  imports so future Layer-B modules integrate without modifying `ext/__init__.py`.

### 4. `entry_points(group="pyfiji.plugins")` contract

Third-party Python packages can register PyFiji GUI and macro plugins in `pyproject.toml`:

```toml
[project.entry-points."pyfiji.plugins"]
my_plugin = "my_pkg.pyfiji_plugin:get_plugins"
```

`pyfiji.ext.entry_points` discovers all entry points in group `"pyfiji.plugins"` (accepting an
optional `entry_points_provider` parameter for deterministic testing without modifying
`site-packages`) and supports three payload shapes:

1. **Command descriptors (dict, tuple, list, or zero-argument callable returning them):**
   * Dict form: `{"menu": "Plugins>MyPkg", "label": "Run Me", "command": MyPluginClass, "arg": ""}`
     (with optional `"shortcut"` or `"Label[K]"` accelerator syntax).
   * Tuple form: `(menu_path, label, command)` or `(menu_path, label, command, arg)`.
   * `command` may be an ImageJ-style `PlugIn` class (`run(self, arg)`), a `PlugInFilter`
     class (`setup(self, arg, imp)` + `run(self, ip)`), an instance of either, a plain Python
     callable (`fn()` or `fn(arg)`), or a dotted `"module.ClassName"` import string.
2. **`pyfiji.config` text string or plugin directory path (`os.PathLike` / `str`):**
   * Reuses `pyfiji.plugins` / `Menus.installJarPlugin` line parsing and menu routing
     semantics (`Plugins>Sub`, bare `"Label"`, or any menu path such as `File>Import`).
3. **Explicit registration hook (`register_pyfiji_plugin`):**
   * An entry point whose name is `register_pyfiji_plugin`, or a loaded module/object exposing
     a callable `register_pyfiji_plugin(menus)` attribute, receives `menus` (or `None` in
     headless mode) directly.

Menu rows are added via `menus.add_plug_in_item` (creating missing submenus on demand) and
commands are registered via `executer.register`, so GUI clicks go through
`executer.do_command` (worker thread, progress/status marshalling, exception recovery) and
macros/scripts reach them via `IJ.run` / `executer.run_with_options` / `pyfiji.api.run`. A
broken entry point is logged via `IJ.log` and skipped so it never prevents PyFiji from
starting.

### 5. Stable public Python API (`pyfiji.api`, resolving #102)

`pyfiji.api` provides a small, documented, Pythonic facade over `pyfiji.ij1` for scripts,
notebooks, and plugins:

* `to_numpy(imp, *, copy=False, hyperstack=False) -> np.ndarray` — zero-copy view of
  `ImagePlus` pixel buffers when backed by `ArrayPlanes`: `(H, W)` for single slices,
  `(N, H, W)` for multi-slice stacks, `(T, Z, C, H, W)` when `hyperstack=True`, and trailing
  `(..., 3)` `uint8` RGB channels for `COLOR_RGB` images.
* `from_numpy(arr, title="Untitled", *, rgb=False, calibration=None, show=False) -> ImagePlus`
  — wraps `uint8`, `uint16`, and `float32` without copying, explicitly converts `float64`,
  signed/wide integers, and `bool` (to 8-bit `0`/`255`), packs `(..., 3)` arrays when
  `rgb=True`, and optionally registers or displays the resulting `ImagePlus`.
* `roi_to_mask(roi, shape) -> np.ndarray` — converts any `ij1` `Roi` (`RECTANGLE`, `OVAL`,
  `POLYGON`, `FREEROI`, `TRACED_ROI`, `COMPOSITE` / `ShapeRoi`, `POINT`, `LINE`) into a 2D
  boolean `(H, W)` mask clipped to `shape`.
* `mask_to_roi(mask) -> Roi | None` — converts a 2D boolean mask into an `ij1` selection ROI
  via `threshold_to_selection.convert`, returning `None` for an empty mask.
* `results_to_dicts(rt=None) -> list[dict]` and
  `dicts_to_results(rows, title="Results", show=False) -> ResultsTable` — converts between
  ImageJ `ResultsTable` (defaulting to the active system table) and plain Python row dicts.
* `active_image() -> ImagePlus | None`, `open_image(path) -> ImagePlus`, and
  `run(command, options="", imp=None)` — high-level session helpers.

This resolves [#102](https://github.com/aseeber/PyFiji/issues/102): third-party Python code
that wants a stable Pythonic surface imports `pyfiji.api`, while ports aiming for ImageJ 1.54p
parity continue to import `pyfiji.ij1` directly under ADR 0020's source-citation guarantee.

## Consequences

* **Layer A stays clean and auditable.** `pyfiji.ij1` keeps its strict transcription rules,
  one-way dependency graph, and `invented == 0` survey ratchet untouched.
* **Plugins have two complementary distribution channels.** Drop-in `<imagej dir>/plugins/`
  directories (`pyfiji.config`, ADR 0020) remain unchanged alongside `pip`-installed
  `entry_points(group="pyfiji.plugins")` packages.
* **No GPL contamination.** Cleanroom mathematics and permissive Python packages give PyFiji
  a clear legal boundary as bioimaging features grow beyond stock ImageJ 1.54p.
* **Headless and GUI parity.** Wiring `ext.install` in `MainWindow._build_menus`,
  `pyfiji.__main__`, and `workflows/run.py` guarantees that Layer-B commands behave the same
  in interactive sessions, `--batch` runs, and automated workflows.

## Considered options

* **Put extensions directly inside `pyfiji.ij1`.** Rejected: breaks `tests/test_provenance.py`'s
  closed list of non-transcriptions under `ij1/` and blurs the boundary between measured
  ImageJ 1.54p parity and Python-native extensions.
* **Require `pyfiji.config` directories for all plugins (no `entry_points`).** Rejected:
  forces Python package authors to ship a manual copy step outside `pip install`, whereas
  `importlib.metadata.entry_points` is the standard Python discovery mechanism (used by
  napari, pytest, and scikit-image).
* **Expose raw `ArrayPlanes` / `ResultsTable` internals as the only scripting API.**
  Rejected: forces every script author to learn packed `0xFFRRGGBB` `uint32` buffers, 5D
  `(T, Z, C, H, W)` indexing, and sparse `ResultsTable` slot layouts. `pyfiji.api` hides those
  details without copying pixel memory.

## Addendum (2026-12-31) — Leica LIF dependency

Leica LIF support uses GPLv3 `readlif` through the separate, opt-in `[lif-gpl]`
extra. `[formats]` contains the permissive Python packages `nd2`, `czifile`,
and `zarr`. `[all]` combines `gui`, `codecs`, `fast`, and `formats`.
`[formats]`, `[all]`, and the headless and GUI container images have no
GPLv3 dependencies. The GUI extra and GUI container use
`PySide6-Essentials` under LGPLv3.
