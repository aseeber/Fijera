# CLI Reference

Both `fijera` (recommended) and `pyfiji` (legacy compatibility alias) expose the same command-line parser implemented in `src/pyfiji/__main__.py`. You can also invoke it as `python -m fijera` or `python -m pyfiji`.

## Quick Overview

```bash
fijera                                                # launch GUI (empty main window)
fijera --version                                      # print version and exit
fijera --info [--json]                                # environment, codecs, formats, theme, crash log
fijera --list-plugins [--json]                        # discovered directory & entry-point plugins
fijera --inspect PATH [--qc-report QC.html] [--json]  # inspect image / OME-Zarr metadata
fijera --doctor MACRO [...] [--ijpath DIR] [--strict] [--json]
fijera --doctor MACRO [...] --rewrite-bioformats [--in-place | -o PATH]
fijera --to-python MACRO [-o PATH]
fijera --check-plugins [--ijpath DIR] [--json]
fijera --init-plugin NAME [--dir DIR]
fijera --cite [bibtex|text]                           # print software citation (default: bibtex)
fijera --batch [SCRIPT [ARG]] [--eval CODE|-] [--run CMD] [--set K=V] [--trace] [--strict] [--json]
fijera --batch-folder DIR [options]                   # headless folder processing
fijera --pipeline PATH [--set KEY=VAL] [--dry-run] [--report PATH] [--methods PATH] [--quarep-report PATH] [--json]
```

## Diagnostics & Info (Mutually Exclusive)

Only one of these flags may be passed at a time, and none can be combined with execution flags (`--batch`, `--batch-folder`, `--pipeline`, `--macro`, `--eval`, `--run`).

| Flag | Description |
| --- | --- |
| `-V`, `--version` | Print `<brand> <version>` and exit. |
| `--info` | Print display-free environment, Python, platform, Qt, theme, crash-log, codec, optional-format, supported-extension, and plugin diagnostics. |
| `--list-plugins` | List discovered `<ijpath>/plugins/*/pyfiji.config` directory plugins and `fijera.plugins` / `pyfiji.plugins` entry-point plugins without executing them. |
| `--inspect PATH` | Inspect metadata (format, shape, axes, dtype, dims, voxel size, channels, pyramid levels, OME-Zarr version, series, compression, endianness) for an image file or OME-Zarr store. Pair with `--qc-report PATH` for an HTML QC report. |
| `--doctor MACRO [...]` | Statically scan one or more `.ijm` macro files for literal `run(...)` and `open(...)` calls, dynamic calls, unported commands, and missing optional readers. Honors `--ijpath`, `--strict`, and `--rewrite-bioformats` (`--in-place` or `-o`/`--output`). |
| `--to-python MACRO` | Transpile an `.ijm` macro file to Python (`from fijera import api`), writing to stdout or `-o`/`--output`. |
| `--check-plugins` | Validate discovered `<ijpath>/plugins/*/pyfiji.config` and `entry_points` plugins against Fijera registries without mutating menus (supports `--ijpath` and `--json`). |
| `--init-plugin NAME` | Scaffold a starter co-installable `fijera_<name>` plugin package (pair with `--dir DIR`). |
| `--cite [bibtex\|text]` | Print a software citation generated from `CITATION.cff` (defaults to `bibtex` when no style argument is given). |

### Output & Strictness Modifiers

| Flag | Valid With | Description |
| --- | --- | --- |
| `--json` | `--info`, `--list-plugins`, `--inspect`, `--doctor`, `--check-plugins`, `--batch`, `--batch-folder`, `--pipeline` | Emit machine-readable JSON on stdout. |
| `-q`, `--quiet` | All modes | Suppress non-error prefs/props startup chatter and batch progress output. |
| `--strict` | `--doctor`, `--batch` | Exit with code `1` when `--doctor` finds compatibility issues or when `--batch` encounters a `MacroError`. |
| `-o`, `--output PATH` | `--to-python`, `--doctor --rewrite-bioformats` | Output file path (cannot be combined with `--in-place`). |
| `--dir DIR` | `--init-plugin` | Parent directory in which to create the scaffolded plugin package. |
| `--rewrite-bioformats` | `--doctor` | Rewrite `run("Bio-Formats Importer", ...)` calls to `open(...)` (pair with `--in-place` or `-o`/`--output`). |
| `--in-place` | `--doctor --rewrite-bioformats` | Overwrite the input `.ijm` macro file in place when rewriting Bio-Formats calls. |

## GUI Startup & Preferences

| Flag | Description |
| --- | --- |
| `--open FILE` | Open an image file on startup (validated before showing the main window). |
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

`--batch-folder DIR` runs `--macro`, `--eval`, `--run`, or format conversion (`--output-format`) across matching files in `DIR` without Qt. It cannot be combined with `--batch` or `--pipeline`.

| Flag | Description |
| --- | --- |
| `--batch-folder DIR` | Input directory containing images to process. |
| `--pattern GLOB` | Comma-separated glob pattern(s) (default: `*.tif*`). |
| `--recursive` | Recurse into subdirectories. |
| `--out-dir DIR` | Output directory (sets `PYFIJI_OUTPUT_DIR` for macros). |
| `--output-format`, `--out-format FMT` | Optional export format: `ome-zarr`, `ome-tiff`, `tiff`, or `png`. |
| `--pyramid-levels N` | Multiscale pyramid levels for OME-Zarr output (default: `1`). |
| `--zarr-format {2,3}` | Zarr format version for OME-Zarr output: `2` (OME-NGFF v0.4) or `3` (OME-NGFF v0.5). Default: `2`. |
| `--downsample-mode {mean,max}` | 2x pyramid downsampling mode for OME-Zarr output (default: `mean`). |
| `--virtual` | Open TIFF/OME-TIFF stacks lazily via `VirtualStack`. |
| `--fail-fast` | Stop on the first file error instead of continuing. |
| `--dry-run` | Discover and plan outputs without running or writing files. |
| `--resume` | Skip input files whose target output already exists. |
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

All `--batch-folder`-only flags (`--pattern`, `--recursive`, `--out-dir`, `--virtual`, `--fail-fast`, `--resume`, `--output-format`, `--pyramid-levels`, `--zarr-format`, `--downsample-mode`, `--workers`, `--limit`, `--max-tasks-per-child`, `--progress`) fail with a CLI usage error if passed without `--batch-folder`.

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
| `PYFIJI_OUTPUT_DIR` | Set automatically by `--batch-folder --out-dir DIR` for macro scripts. |
| `PYFIJI_LIVE_FIJI` | Test-suite opt-in (`1`) for live-Fiji retake tests in `tests/test_launch_provenance.py`. |

## Exit Codes

- `0`: success (including `--batch` macro errors when `--strict` is omitted, and `--doctor` warnings when `--strict` is omitted).
- `1`: expected runtime/domain error (`OSError`, `ValueError`, `RuntimeError`, `NotTranscribed`), missing file, `--batch-folder` with `failed > 0`, `--doctor --strict` with compatibility issues, or `--batch --strict` with a `MacroError`.
- `2`: invalid CLI argument combination (raised by `argparse.ArgumentParser.error`).
