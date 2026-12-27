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
fijera --cite [bibtex|text]                           # print software citation (default: bibtex)
fijera --batch [SCRIPT [ARG]] [--eval CODE] [--run CMD] [--strict]
fijera --batch-folder DIR [options]                   # headless folder processing
fijera --pipeline PATH [--set KEY=VAL] [--dry-run] [--report PATH] [--json]
```

## Diagnostics & Info (Mutually Exclusive)

Only one of these flags may be passed at a time, and none can be combined with execution flags (`--batch`, `--batch-folder`, `--pipeline`, `--macro`, `--eval`, `--run`).

| Flag | Description |
| --- | --- |
| `-V`, `--version` | Print `<brand> <version>` and exit. |
| `--info` | Print display-free environment, Python, platform, Qt, theme, crash-log, codec, optional-format, supported-extension, and plugin diagnostics. |
| `--list-plugins` | List discovered `<ijpath>/plugins/*/pyfiji.config` directory plugins and `fijera.plugins` / `pyfiji.plugins` entry-point plugins without executing them. |
| `--inspect PATH` | Inspect metadata (format, shape, axes, dtype, dims, voxel size, channels, pyramid levels, OME-Zarr version, series, compression, endianness) for an image file or OME-Zarr store. Pair with `--qc-report PATH` for an HTML QC report. |
| `--doctor MACRO [...]` | Statically scan one or more `.ijm` macro files for literal `run(...)` and `open(...)` calls, dynamic calls, unported commands, and missing optional readers. Honors `--ijpath` and `--strict`. |
| `--cite [bibtex\|text]` | Print a software citation generated from `CITATION.cff` (defaults to `bibtex` when no style argument is given). |

### Output & Strictness Modifiers

| Flag | Valid With | Description |
| --- | --- | --- |
| `--json` | `--info`, `--list-plugins`, `--inspect`, `--doctor`, `--batch-folder`, `--pipeline` | Emit machine-readable JSON on stdout. |
| `--strict` | `--doctor`, `--batch` | Exit with code `1` when `--doctor` finds compatibility issues or when `--batch` encounters a `MacroError`. |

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
| `--batch [SCRIPT [ARG]]` | Run a macro/script file, `--eval` snippet, or `--run` command headlessly in batch mode without Qt and exit. Accepts at most 2 positional arguments (`SCRIPT` and optional `ARG`). |
| `--macro SCRIPT [ARG]` | Run a macro or script after GUI startup (or as the macro executed per file with `--batch-folder`). |
| `--eval CODE` | Evaluate an inline macro string and print any return value. Combines with `--batch` or `--batch-folder`. |
| `--run COMMAND` | Run a registered menu command by label. Combines with `--batch` or `--batch-folder`. |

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
| `--results-csv PATH` | Write aggregated `ResultsTable` rows from all succeeded files to CSV. |
| `--report PATH` | Write a JSON run summary report to `PATH`. |
| `--qc-report PATH` | Write an HTML QC contact-sheet report to `PATH`. |
| `--json` | Print the batch summary dict as JSON. |

All `--batch-folder`-only flags (`--pattern`, `--recursive`, `--out-dir`, `--virtual`, `--fail-fast`, `--resume`, `--output-format`, `--pyramid-levels`, `--zarr-format`, `--downsample-mode`, `--results-csv`) fail with a CLI usage error if passed without `--batch-folder`.

## Declarative Pipelines (`--pipeline`)

| Flag | Description |
| --- | --- |
| `--pipeline PATH` | Run a declarative JSON or YAML pipeline headlessly and exit. Cannot be combined with `--batch` or `--batch-folder`. |
| `--set KEY=VALUE` | Override a pipeline variable (repeatable). Requires `--pipeline`. |
| `--dry-run` | Validate and plan pipeline execution without writing outputs. |
| `--report PATH` | Write a JSON execution summary report to `PATH`. |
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
