# CLI Reference

Both `fijera` (recommended) and `pyfiji` (legacy compatibility alias) expose the same command-line parser implemented in `src/pyfiji/__main__.py`. You can also invoke it as `python -m fijera` or `python -m pyfiji`.

## Quick Overview

```bash
fijera                                                # launch GUI (empty main window)
fijera img1.tif [img2.nd2 ...]                        # launch GUI and open one or more images
fijera --with-bioimaging                              # launch GUI with opt-in bioimaging plugin suite
fijera --version                                      # print version and exit
fijera --info [--json]                                # environment, codecs, formats, packages, theme, crash log, acceleration
fijera --list-plugins [--json]                        # discovered directory & entry-point plugins
fijera --list-steps [--json]                          # list declarative --pipeline built-in steps
fijera --inspect PATH [--qc-report QC.html] [--json]  # inspect image / OME-Zarr metadata
fijera --convert IN -o OUT [--scene S] [--level N] [--output-format FMT] [--overwrite] [--json]
fijera --doctor MACRO [...] [--ijpath DIR] [--strict] [--json]
fijera --doctor MACRO [...] --rewrite-bioformats [--in-place | -o PATH]
fijera --to-python MACRO [-o PATH]
fijera --check-plugins [--ijpath DIR] [--json]
fijera --init-plugin NAME [--dir DIR] [--license SPDX]
fijera --cite [bibtex|text]                           # print software citation (default: bibtex)
fijera --batch [SCRIPT [ARG]] [--eval CODE|-] [--run CMD] [--set K=V] [--trace] [--strict] [--json]
fijera --batch-folder DIR [options]                   # headless folder processing (--scene / --all-scenes)
fijera --pipeline PATH [--set KEY=VAL] [--dry-run] [--report PATH] [--methods PATH] [--quarep-report PATH] [--json]
```

## Diagnostics, Conversion & Info (Mutually Exclusive)

Only one of these flags may be passed at a time, and none can be combined with execution flags (`--batch`, `--batch-folder`, `--pipeline`, `--macro`, `--eval`, `--run`) or positional `FILE` arguments.

| Flag | Description |
| --- | --- |
| `-V`, `--version` | Print `<brand> <version>` and exit. |
| `--info` | Print display-free environment, Python, platform, Qt, theme, crash-log, codec, optional-format, optional scientific package (`scipy`, `dask`, `xarray`, `pandas`, `anndata`, `h5py`), supported-extension, and plugin diagnostics. |
| `--list-plugins` | List discovered `<ijpath>/plugins/*/pyfiji.config` directory plugins and `fijera.plugins` / `pyfiji.plugins` entry-point plugins without executing them. |
| `--list-steps` | List all declarative `--pipeline` built-in (and registered) step operations and exit (supports `--json`). |
| `--inspect PATH` | Inspect metadata (format, shape, axes, dtype, dims, voxel size, channels, pyramid levels, OME-Zarr version, series, compression, endianness) for an image file or OME-Zarr store. Pair with `--qc-report PATH` for an HTML QC report. |
| `--convert PATH` | Zero-JVM single-file headless format converter. Requires `-o`/`--output PATH` and supports `--scene`, `--level`, `--output-format`/`--out-format`, `--pyramid-levels`, `--zarr-format`, `--downsample-mode`, `--overwrite`, and `--json`. |
| `--doctor MACRO [...]` | Statically scan one or more `.ijm` macro files for literal `run(...)` and `open(...)` calls, dynamic calls, unported commands, and missing optional readers. Honors `--ijpath`, `--strict`, and `--rewrite-bioformats` (`--in-place` or `-o`/`--output`). |
| `--to-python MACRO` | Transpile an `.ijm` macro file to Python (`from fijera import api`), writing to stdout or `-o`/`--output`. |
| `--check-plugins` | Validate discovered `<ijpath>/plugins/*/pyfiji.config` and `entry_points` plugins against Fijera registries without mutating menus (supports `--ijpath` and `--json`). |
| `--init-plugin NAME` | Scaffold a starter co-installable `fijera_<name>` plugin package (pair with `--dir DIR` and `--license SPDX`, defaulting to `MIT`). |
| `--cite [bibtex\|text]` | Print a software citation generated from `CITATION.cff` (defaults to `bibtex` when no style argument is given). |

### Acceleration diagnostics

`fijera --info --json` includes an `"acceleration"` object. It reports
`native_installed`, `native_version`, `native_api_version`, `native_compatible`,
`native_disabled_by_env`, `native_enabled`, `native_partial_legacy`,
`native_mode`, `macro_jit_disabled_by_env`, and `macro_jit_enabled`.

| `native_mode` | Meaning |
| --- | --- |
| `"full"` | An API v2 or newer accelerator is enabled. `native_enabled` is true. |
| `"legacy_partial"` | Compatible kernels can run with the API v1 accelerator. `native_partial_legacy` is true. |
| `"disabled"` | The installed accelerator is disabled by `FIJERA_NO_ACCEL`. |
| `"incompatible"` | An accelerator is installed but its API is unsupported. |
| `"unavailable"` | The accelerator module could not be loaded. |

`fijera-accel 0.2.0` exports `API_VERSION = 2` and `CAPABILITIES`, a tuple of
capability names (`bicubic_nan_tie`, `checked_bounds`, `outliers_f32`). Fijera
uses compatible kernels from the legacy `0.1.0` package automatically and falls
back to pure Python for unavailable kernels. Set `FIJERA_NO_ACCEL=1` to disable native kernels. The Macro JIT runs
automatically for eligible macro code. Set `FIJERA_NO_MACRO_JIT=1` to use normal
macro interpretation.

### Metadata inspection errors

When a file needs an optional reader that is missing, `fijera --inspect PATH --json`
exits with status 1 and emits a JSON object on stdout. It contains `"ok": false`,
`"exit_code": 1`, an `"error"` string with the reader or install hint, and an
`"errors"` array with the error's `"kind"` (for example, `"ImportError"`) and
`"message"`. The CLI also prints a human-readable error on stderr.

### Output & Strictness Modifiers

| Flag | Valid With | Description |
| --- | --- | --- |
| `--json` | `--info`, `--list-plugins`, `--list-steps`, `--inspect`, `--convert`, `--doctor`, `--check-plugins`, `--batch`, `--batch-folder`, `--pipeline` | Emit machine-readable JSON on stdout. |
| `-q`, `--quiet` | All modes | Suppress non-error prefs/props startup chatter, conversion summary lines, and batch progress output. |
| `--strict` | `--doctor`, `--batch` | Exit with code `1` when `--doctor` finds compatibility issues or when `--batch` encounters a `MacroError`. |
| `-o`, `--output PATH` | `--convert`, `--to-python`, `--doctor --rewrite-bioformats` | Output file or store path (cannot be combined with `--in-place`). |
| `--overwrite` | `--convert` | Allow replacement of an existing destination. Files are staged and checked before publication. |
| `--level N` | `--convert` | Select a multiscale pyramid resolution level (`>= 0`) when converting pyramidal formats or OME-Zarr stores. |
| `--dir DIR` | `--init-plugin` | Parent directory in which to create the scaffolded plugin package. |
| `--license SPDX` | `--init-plugin` | SPDX license identifier written into `pyproject.toml` and `LICENSE` (default: `MIT`). |
| `--rewrite-bioformats` | `--doctor` | Preview safe rewrites of literal `run("Bio-Formats Importer", ...)` calls as `open(...)`. Use `--in-place` or `-o`/`--output` to write the result. |
| `--in-place` | `--doctor --rewrite-bioformats` | Overwrite the input `.ijm` macro file in place when rewriting Bio-Formats calls. |

Use `--strict` for scripted `--batch` runs and for `--doctor` compatibility
checks so macro errors and compatibility findings produce a failing exit status.

### Rewriting Bio-Formats imports

`--doctor FILE --rewrite-bioformats` reads each input as strict UTF-8. It
rewrites literal `Bio-Formats Importer` and `Bio-Formats Windowless Importer`
commands with one `open=` path. Only these literal options may surround it.

- `autoscale`, `roimanager`, `windowless`, `quiet`
- `color_mode=Default`, `color_mode=Composite`, `color_mode=Grayscale`
- `view=Hyperstack`, `view=Standard ImageJ`, `view=[Standard ImageJ]`
- `stack_order=XYCZT`, `stack_order=Default`

The scanner decodes macro escapes before checking the options. It accepts
literal paths and these dynamic forms.

- `"open=[" + dir + file + "] autoscale"` encloses the path in literal
  brackets. Inside them, `+` can join strings, variables, array lookups with
  a variable or integer index, and `getDirectory("…")` with a literal argument.
- `"open=/data/" + stem + ".czi quiet"` uses one such dynamic term in a bare
  path ending in a literal extension (a dot followed by letters or digits).
- `"open=" + path` or `"open=" + path + " autoscale"` uses a single variable
  for the entire bare path.

These checks cover the expression's structure. The scanner cannot inspect
runtime values. Supply only path text, using brackets for paths with spaces.
Bare concatenations such as `"open=" + dir + file` and `"open=" + dir + opts`
are refused, as are dynamic options and unsupported options such as `series_*`,
`split_channels`, channel, Z or time ranges, `crop`, and `use_virtual_stack`.
The scanner flags importer names assembled from string literals and dynamic
command expressions containing a `Bio-Formats` literal fragment. It cannot
identify an importer named solely by a variable.

A flagged call or invalid UTF-8 in any input exits with code `1` before any
file is written. `--output` accepts a single input macro. Both `--in-place`
and `--output` stage the text beside each destination, then replace each
file atomically. A failure during replacement can leave earlier files updated.

## GUI Startup & Preferences

| Flag | Description |
| --- | --- |
| `FILE [FILE ...]` | Optional positional image path(s) to validate and open on GUI startup (may be combined with `--open`). |
| `--open FILE` | Open an image file on startup (validated before showing the main window). |
| `--with-bioimaging` | Opt in to registering the built-in Layer-B bioimaging GUI plugin suite (`pyfiji.ext.bioimaging_plugins`). Disabled on bare startup so `invented == 0` holds by default. |
| `--demo` | Open a synthetic `2048x2048` 16-bit image with a sample ROI. |
| `--no-prefs` | Ignore `~/.imagej/IJ_Prefs.txt` and `~/Fijera/Fijera_Prefs.txt` (and legacy `~/PyFiji/PyFiji_Prefs.txt` fallback) and run on ImageJ 1.x defaults. |
| `--theme {light,dark,system}` | Select UI color theme (`light`, `dark`, or `system`). Overrides `FIJERA_THEME` and saved `.fijera.theme` preference. |
| `--ijpath DIR` | Point Fijera at an ImageJ directory for plugins, macros, preferences, and `IJ.getDirectory("imagej")`. |

## Macro, Script & Command Execution

| Flag | Description |
| --- | --- |
| `--batch [SCRIPT [ARG]]` | Run a macro/script file, `--eval` snippet, or `--run` command headlessly in batch mode without Qt and exit. Accepts at most 2 positional arguments (`SCRIPT` and optional `ARG`), plus `--set KEY=VALUE` (`#@` parameters), `--results-csv PATH`, `--json`, `--strict`, and debugger flags (`--trace`, `--break`, `--watch`, `--trace-json`). |
| `--macro SCRIPT [ARG]` | Run a macro or script after GUI startup (or as the macro executed per file with `--batch-folder`). |
| `--eval CODE` | Evaluate an inline macro string (or `-` to read macro code from `stdin` in `--batch` / `--batch-folder`) and print any return value. Combines with `--batch` or `--batch-folder`. |
| `--run COMMAND` | Run a registered menu command by label. Combines with `--batch` or `--batch-folder`. |
| `--trace` | Enable step-by-step macro line tracing in `--batch` mode. |
| `--break LINES` | Set comma-separated line-number breakpoint(s) for `--batch --trace` (repeatable). |
| `--watch EXPR` | Watch a variable or expression at each traced line in `--batch --trace` (repeatable). |
| `--trace-json PATH` | Write structured macro execution trace JSON in `--batch` mode. |

## Headless Folder Batch Processing (`--batch-folder`)

`--batch-folder DIR` runs `--macro`, `--eval`, `--run`, `--pipeline`, or format conversion (`--output-format`) across matching files in `DIR` without Qt. It cannot be combined with `--batch`.

| Flag | Description |
| --- | --- |
| `--batch-folder DIR` | Input directory containing images to process. |
| `--pattern GLOB` | Comma-separated glob pattern(s) (default: `*.tif*`). |
| `--recursive` | Recurse into subdirectories. |
| `--out-dir DIR` | Output directory (sets `FIJERA_OUTPUT_DIR` and `PYFIJI_OUTPUT_DIR` for macros). |
| `--output-format`, `--out-format FMT` | Optional export format: `ome-zarr`, `ome-tiff`, `tiff`, or `png` (with `--convert`, also `jpeg`, `nifti`, `mrc`, `nrrd`). |
| `--pyramid-levels N` | Multiscale pyramid levels for OME-Zarr output (default: `1`; valid with `--batch-folder` or `--convert`). |
| `--zarr-format {2,3}` | Zarr format version for OME-Zarr output: `2` (OME-NGFF v0.4) or `3` (OME-NGFF v0.5). Default: `2` (valid with `--batch-folder` or `--convert`). |
| `--downsample-mode {mean,max}` | 2x pyramid downsampling mode for OME-Zarr output (default: `mean`; valid with `--batch-folder` or `--convert`). |
| `--virtual` | Open TIFF/OME-TIFF stacks lazily via `VirtualStack`. |
| `--scene SCENE` | Select a 0-based scene/series index or exact scene name per file (valid with `--batch-folder` or `--convert`; cannot be combined with `--all-scenes`). |
| `--all-scenes` | Expand every scene/series in each discovered file via `list_scenes()` and process each independently (writes `_scene<N>` outputs when `--out-dir` is set). |
| `--fail-fast` | Stop on the first file error instead of continuing. |
| `--dry-run` | Discover and plan outputs without running or writing files. |
| `--resume` | Skip items with a complete target output. Set `--out-dir` and an explicit `--output-format` such as `tiff` to give each item a target. |
| `--results-csv PATH` | Write aggregated `ResultsTable` rows from all succeeded files (or a single `--batch` run) to CSV. |
| `--workers N` | Run `--batch-folder` in parallel across `N` worker processes (integer `>= 1` or `"auto"`). |
| `--limit N` | Process at most `N` matching files in `--batch-folder`. |
| `--max-tasks-per-child N` | Recycle `--batch-folder` worker processes after `N` tasks. |
| `--progress` | Emit per-file progress updates in `--batch-folder`. |
| `--pipeline PATH` | Execute a declarative JSON/YAML pipeline per matching file in `--batch-folder` (pair with `--set KEY=VALUE`). |
| `--set KEY=VALUE` | Override a pipeline variable or `#@` script parameter (repeatable; valid with `--pipeline`, `--batch`, or `--batch-folder`). |
| `--report PATH` | Write a JSON run summary report to `PATH`. |
| `--qc-report PATH` | Write an HTML QC contact-sheet report to `PATH`. |
| `--methods PATH` | Write reproducible QUAREP-LiMi methods text/bundle to `PATH` (valid with `--batch-folder` or `--pipeline`). |
| `--quarep-report PATH` | Write a structured QUAREP-LiMi JSON report to `PATH` (valid with `--batch-folder` or `--pipeline`). |
| `--json` | Print the batch summary dict as JSON. |

File exports are staged beside their destinations and checked before
publication. With `--resume --results-csv PATH`, rows for a successfully
reprocessed input and scene replace its old rows, even if it now yields zero
rows. Skipped, failed, or unstarted items retain their old rows, as do items
outside the current run. The reconciled CSV is replaced atomically.

All `--batch-folder`-only flags (`--pattern`, `--recursive`, `--out-dir`, `--virtual`, `--all-scenes`, `--fail-fast`, `--resume`, `--workers`, `--limit`, `--max-tasks-per-child`, `--progress`) fail with a CLI usage error if passed without `--batch-folder`. Shared conversion flags (`--scene`, `--output-format`, `--pyramid-levels`, `--zarr-format`, `--downsample-mode`) require either `--batch-folder` or `--convert`.

## Declarative Pipelines (`--pipeline`)

| Flag | Description |
| --- | --- |
| `--pipeline PATH` | Run a declarative JSON or YAML pipeline headlessly and exit. Cannot be combined with `--batch` (and when passed with `--batch-folder`, runs per matching file). |
| `--set KEY=VALUE` | Override a pipeline variable (repeatable). Requires `--pipeline`, `--batch`, or `--batch-folder`. |
| `--dry-run` | Validate and plan pipeline execution without writing outputs. |
| `--report PATH` | Write a JSON execution summary report to `PATH`. |
| `--methods PATH` | Write reproducible QUAREP-LiMi methods text/bundle to `PATH`. |
| `--quarep-report PATH` | Write a structured QUAREP-LiMi JSON report to `PATH`. |
| `--json` | Print the structured pipeline result as JSON. |

## Environment Variables

| Variable | Purpose |
| --- | --- |
| `FIJERA_THEME` | Default UI theme mode (`light`, `dark`, or `system`) when `--theme` is not supplied. |
| `FIJERA_CRASH_LOG` | Override the default desktop crash log path (`~/Fijera/crash.log`). |
| `FIJERA_BIOIMAGING_SUITE` | Opt-in (`1`) to register the built-in Layer-B bioimaging GUI plugin suite (`pyfiji.ext.bioimaging_plugins`). |
| `FIJERA_OUTPUT_DIR` / `PYFIJI_OUTPUT_DIR` | Set automatically by `--batch-folder --out-dir DIR` for macro and Python scripts. |
| `FIJERA_INPUT_FILE` / `PYFIJI_INPUT_FILE` | Set automatically by `--batch-folder` to the active input image path. |
| `PYFIJI_SCENE` / `FIJERA_SCENE` | Set automatically by `--batch-folder` when `--scene` or `--all-scenes` selects a scene. |
| `PYFIJI_LIVE_FIJI` | Test-suite opt-in (`1`) for `fiji_live`-marked tests that invoke a local Fiji installation. |

## Exit Codes

- `0`: success (including `--batch` macro errors when `--strict` is omitted, and `--doctor` warnings when `--strict` is omitted).
- `1`: expected runtime/domain error (`OSError`, `ValueError`, `RuntimeError`, `NotTranscribed`), missing file, `--batch-folder` with `failed > 0`, `--doctor --strict` with compatibility issues, `--doctor --rewrite-bioformats` with invalid UTF-8 or unsafe calls, or `--batch --strict` with a `MacroError`.
- `2`: invalid CLI argument combination (raised by `argparse.ArgumentParser.error`).
