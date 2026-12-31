# Fijera Unbuilt & Refusal Inventory

Fijera (formerly PyFiji) transcribes ImageJ 1.x (`ij.*`) faithfully and refuses honestly with
`NotTranscribed` (or `NeedsMechanism` / `NotBuilt` / `NoFaithfulForm`) wherever a
mechanism, branch, or platform feature has not been transcribed. Rather than guessing or
silently returning wrong pixels, unbuilt paths fail by naming what is missing.

The canonical implementation modules are `pyfiji.ij1.*`; `fijera.ij1.*` aliases them, and the
Fiji compatibility shims under `ij.*` (see [`scripting.md`](scripting.md)) raise the same
exceptions from the same transcriptions.

Because Fijera's code and refusal tables move with every batch, run the live census tools
in this repository whenever you want exact current counts:

- Menu backlog and partition: `python tools/command_survey.py --pane backlog`
- Method- and branch-level `NotTranscribed` refusals: `python tools/port_barrier.py --census`
- Named absences in docstrings: `python tools/silent_arms.py`

---

## 1. Menu Items Refusing by Name

### `executer.MECHANISM_GAPS`

These registered ImageJ 1.x menu rows are transcribed up to a declared missing mechanism
and raise `NeedsMechanism` naming what they lack (`File > New > Text Window`,
`Plugins > New > Macro`, `Plugins > New > Macro Tool`, and
`Plugins > Macros > Startup Macros...` now run in `Editor` as of Batch 11;
`Plugins > Install... ` and `File > Print...` now run as of Batch 22;
`Image > Overlay > Labels...` and `ij.gui.Overlay` label properties now run as of Batch 23 / #650;
`Plugins > Utilities > Threads` (`ThreadLister`) now runs under ADR 0018 R1 as of PR #660 / #652
— `0` `MECHANISM_GAPS` rows remain):

_None — every `executer.MECHANISM_GAPS` row now runs._

### Registered `NotBuilt` rows

(`Edit > Options > Memory & Threads...` (`ij.plugin.Memory`) now runs as of Batch 11.)

- Shown on the menu bar:
  - `Plugins > Compile and Run...` (`ij.plugin.Compiler`)
- Registered in `executer.COMMANDS` with no menu row on the bar (networked sample images):
  - `Bridge (174K)` (`ij.plugin.URLOpener("bridge.gif")`)
  - `Lena (68K)` (`ij.plugin.URLOpener("lena-std.tif")`)

### Transcribed classes whose default click arm still refuses (`an unbuilt arm`)

(`Edit > Options > Arrow Tool...` (`ArrowToolOptions`) default click now runs via
`Toolbar.setTool` / `setTool2` as of Batch 11. `File > Save As > AVI... `
(`filter.AVI_Writer`) now runs across uncompressed, PNG, and JPEG modes on grayscale, RGB,
composite/hyperstack, and overlay stacks as of Batch 21 — no `an unbuilt arm` rows remain.)

### `Executer` ladder rungs (`executer.LADDER_GAPS`)

Menu leaves without a command-table entry fall through `Executer.else_branch`:

- `File > Open Recent > ...` runs via `Executer.open_recent` / `opener.open` (Batch 11).
- `Image > Lookup Tables > <name>` (`lut` rung) runs via `Executer.load_lut` / `LutLoader`.
- Installed `.ijm` / `.txt` macro files under `macros/` or `plugins/` (`macro` rung) run
  via `Macro_Runner().run_macro_file`; in-memory `MacroInstaller` declarations without a
  stored program body still refuse via `LADDER_GAPS["macro"]` (`macro interpreter`).
- Local `.ijm` / `.py` examples under `<imagej>/macros/Examples/` (`example` rung) open
  in `Editor` via `Executer.open_example`; non-Python JVM script examples (`.js`, `.bsh`,
  `.java`) and examples absent locally still refuse via `LADDER_GAPS["example"]`
  (`script editor`), while `.rb` / `.clj` examples refuse by language interpreter name.
- Macro-text `Repeat Command` (`repeat` rung, `else_branch(..., repeating=True)`) runs via
  `Macro_Runner().run_macro`.

---

## 2. Deliberate Non-Goals & Fiji-Only Items

These items are intentionally out of scope for Fijera or refused to match ImageJ 1.x /
Fiji boundaries:

- **`Help > Update ImageJ...` (`executer.NO_FAITHFUL_FORM`, `NoFaithfulForm`)**:
  `ij.plugin.ImageJ_Updater` downloads and overwrites `ij.jar`, which has no faithful
  counterpart in a Python port.
- **Non-Python / JVM script engines (`executer.SCRIPT_LANGUAGES`)**:
  `.js` (JavaScript), `.bsh` (BeanShell), `.rb` (Ruby / JRuby), `.clj` (Clojure),
  `.java` (Java compiler), and `.py` Jython scripts (`Python (Jython) interpreter`)
  refuse by name. Fiji-style *Python* scripts are not affected: `from ij import ...`
  scripts run on the `ij.*` compatibility surface documented in
  [`scripting.md`](scripting.md), without a JVM.
- **Undeclared `plugins/*.py` Jython files (ADR 0020)**:
  Under [ADR 0020](https://github.com/aseeber/Fijera/blob/main/docs/adr/0020-python-plugin-contract.md) and [docs/plugins.md](plugins.md),
  Fijera plugins must live in a subdirectory under `plugins/` with a `pyfiji.config`
  manifest. Bare or undeclared `.py` files under `plugins/` are treated as Fiji Jython
  scripts and are deliberately not imported or executed; they continue to refuse by name.
- **TIFF compression 7 (JPEG-in-TIFF)**:
  ImageJ 1.54p's `ImageReader` has no JPEG-in-TIFF decoder. `TiffDecoder` rejects
  compression 7 except for a thumbnail path for images narrower than 500 pixels
  (`TiffDecoder.java:510–515`). That path leaves the compression set to
  `COMPRESSION_NONE`, so the reader interprets the JPEG stream as raw pixels and
  can display garbage. Fijera's `opener.refuse_compression` raises `NotTranscribed`
  for code 7 at every width to avoid returning those pixels. Workflow `9.35`
  (`compr/jpeg.tif`) records this deliberate refusal.
- **Fiji `Auto Threshold` plugin**:
  `Image > Adjust > Auto Threshold` (`fiji.threshold.Auto_Threshold`) is not an ImageJ 1.x
  `ij.*` command, and is now provided by the cleanroom Layer-B extension
  `pyfiji.ext.auto_threshold` built on all 17 public-domain `ij1.auto_thresholder`
  algorithms (passing `workflow 1.4` when `auto_threshold.install()` is active), alongside
  ImageJ 1.x's own `Image > Adjust > Threshold...` and `IJ.setAutoThreshold`.
- **Fiji plugin JARs & SciJava commands**:
  Commands supplied by external Fiji plugin JARs and SciJava services (`NotIj1` /
  uninstalled `fiji_bridge` entries) are outside ImageJ 1.x transcription scope.

---

## 3. Branch-Level Refusals & Named Absences

On `batch/fq26-wave3`, the live `port_barrier` pins cover **399 modules** and **60
refusing definitions** (6 whole-body and 54 branch). The barrier census counts
**1,219 built, 1,755 refuses, and 10 unresolved** across 2,984 transcribed methods.
The public API has **247 exports** across **42 cleanroom Layer-B modules**.
`packaging/release_check.py` probes **51 display-free modules**.

### Historical snapshots

At Wave 45 (2026-12-15, `0d7ef38d`), the `port_barrier` census scanned 385 Python modules
(8941 definitions) under `src/pyfiji` and found 81 definitions that can raise
`NotTranscribed`. Of those, 8 refuse in their entire body and 73 refuse on particular
branches. Wave 11 had counted 83 definitions (8 whole-body, 75 branch-level). The
`tools/silent_arms.py` census lists 499 named absences across 163 files, none in a
scope that always raises. Use the live call graph and docstring censuses for current
counts and refusal paths.

At `v0.6.0` (2026-12-18, `ce9bf067`) the census is unchanged from the update below: `385`
modules, `8,945` definitions, `75` refusing (`8` whole-body, `67` branch), barrier census
`1165` built, `1800` refuses and `10` unresolved over `2,975` methods, and `silent_arms`
lists `499` named absences across `163` files. The Wave 45 (`0d7ef38d`) figures above are
the historical comparison.

Post-Wave-45 update (Batch AF, Waves 82–85): the `port_barrier` census now scans `385` modules
(`8,945` definitions) and finds `75` definitions that can raise `NotTranscribed` (`8`
whole-body, `67` branch; down from `81/8`). The barrier census reads `1165` built, `1800`
refuses and `10` unresolved over `2,975` methods (`ContrastEnhancer._reset_masked` flipped
`refuses -> built`). The six retired branch refusals in `Commands.run`, `OverlayCommands.run`,
`Selection.run`, `Clipboard.run`, `plugin_filter_runner._reset_outside_mask` and
`RankFilters.run` were each verified against headless `jjs` on `ij-1.54p.jar`.

Batch AM (Waves 106–107, 2026-12-18): the `port_barrier` census now scans `386` modules
(`8,997` definitions), the `+1` being `ui/theme`, the Light / Dark / System theme engine.
`75` definitions still raise `NotTranscribed` (`8` whole-body, `67` branch), and the barrier
census still reads `1165` built, `1800` refuses and `10` unresolved over `2,975` methods.
Both refusal pins hold across this batch, so the net change in refusing definitions is zero.

Batch AN (Waves 108–109, 2026-12-18): the `port_barrier` census now scans `387` modules
(`9,028` definitions), the `+1` being `ui/crash_log`, the desktop crash logger. `75`
definitions still raise `NotTranscribed` (`8` whole-body, `67` branch), and the barrier
census still reads `1165` built, `1800` refuses and `10` unresolved over `2,975` methods.
The crash logger adds no refusing definition, so both refusal pins hold again.

Batch AO (Waves 110–111, 2026-12-18): the `port_barrier` census scanned `387` modules, and
its definition count rose `9,028 -> 9,036` (`+8` UI methods in `main_window`, `html_dialog` and
`text_window`, for the desktop `Log` window and the queued `IJ.error` dialog). `75` definitions
still raised `NotTranscribed` (`8` whole-body, `67` branch), and the barrier census stood at
`1165` built, `1800` refuses and `10` unresolved over `2,975` methods, so both refusal pins held.
Finalized Batch AO Tier-2 `batch-gate` (verifying Batch AM + AN + AO at `f0bcbb36`): **`907 s`**
(`15m07s`, `20,675/20,675` reconciled tests, `0` unexpected reds, `PASS_WITH_KNOWN_REDS`).

Batch `batch/overnight-polish` (Waves 112–115, 2026-12-18): the `port_barrier` census continues across
`387` modules and rises `9,036 -> 9,122` definitions (`+12` API/ext exports across Waves 114–115),
while Wave 112 retired 3 branch-level refusals (`75 -> 72` refusing definitions: `8` whole-body,
`64` branch; barrier census `1165` built, `1800` refuses, `10` unresolved over `2,975` methods).
Finalized `batch/overnight-polish` Tier-2 `batch-gate` (at `94cead01`): **`918 s`** (`15m18s`,
`20,770/20,770` reconciled tests, `0` unexpected reds, `PASS_WITH_KNOWN_REDS`).

Batch `batch/daytime-finish` (Waves 116–118, 2026-12-19): the `port_barrier` census scans
`387` modules and `9,127` definitions, with `69` refusing (`7` whole-body, `62` branch;
barrier census `1165` built, `1801` refuses, `10` unresolved over `2,976` methods after Wave 117 added `StackWindow.apply_theme`).
`tools/check_clauses.py` sweeps `60` tools (`792` clauses, `790` firing, `CLAUSE_DEBT = 2`,
`NO_TEST_FIRST = 0`) after adding the `tools/menupopup.py` `findings()` seam.
Finalized `batch/daytime-finish` Tier-2 `batch-gate` (at `fa9cb1ca`): **`946 s`** (`15m46s`,
`20,894/20,894` reconciled tests [`20,696 passed, 186 skipped, 12 failed`], `0` unexpected reds,
`known_reds_now_passing: []`, `PASS_WITH_KNOWN_REDS`, exit `0`; Tier-1 `--tier1` `391` files:
`11,787 passed, 136 skipped, 0 failed in 366.22s`).

Post-`v0.6.0` / `batch/unattended-r1-r4` (2026-12-27): `batch/retire-refusals` (`69 -> 64`,
`7 -> 6` whole-body) and `batch/unattended-r1-r4` (`64 -> 62`, retiring `GaussianBlur.run`
L868 `AttributeError` and `opener._file_type` L665 `OSError`) brought the `port_barrier` census to
`387` modules, `9,187` definitions, `62` refusing (`6` whole-body + `56` branch), with the
barrier census at `1165` built, `1801` refuses, and `10` unresolved over `2,976` methods.
`tools/check_clauses.py` sweeps `61` tools (`800` clauses, `798` firing, `CLAUSE_DEBT = 2`,
`NO_TEST_FIRST = 0`) after adding `tools/macro_flag_reach.py`.

Post-Tiers-1–3 (`batch/tiers-1-3` + M1–M3, 2026-12-27): adding `6` cleanroom Layer-B
modules (`ext/display`, `ext/annotations`, `ext/single_cell`, `ext/assay_qc`, `ext/optics`,
`ext/plugin_scaffold`), `IJ.convert()` (53 retired macro command aliases), `executer.run_with_options`,
`opener.get_file_type` 132-byte header / BigTIFF magic `43` support, `apply_tiled`, and Layer-A/B
kernel speedups brought the `port_barrier` census to **`393` modules, `9,225` definitions,
`62` refusing (`6` whole-body + `56` branch)**, with the barrier census at **`1217` built,
`1749` refuses, and `10` unresolved** over `2,976` transcribed methods.

Wave 1 (`batch/wave1-improvements`, 2026-12-28): adding `ui/function_finder.py`
(`FunctionFinderWindow`) and opt-in `ext/bioimaging_plugins.py` (`11` consolidated Layer-B
commands under `Plugins>Fijera Bioimaging`, `invented == 0` on bare install), removing the
remaining `4` Layer-A `PySide6` imports, breaking the eager `executer` import cascade,
expanding `fijera.api` to `231` exports across `40` Layer-B modules, and adding pyramidal
`.svs`/`.qptiff`, `.lsm`, and optional `h5py` `.ims`/`.h5` readers brought the
`port_barrier` census to **`395` modules, `9,384` definitions, `62` refusing (`6` whole-body
+ `56` branch)**, with the barrier census at **`1217` built, `1752` refuses, and `10`
unresolved** over `2,979` transcribed methods.

Wave 2 (`batch/wave2-improvements`, 2026-12-28): lifting `macro_to_python` to `240/240`
corpus execution with `macro_to_pipeline_yaml`, SciJava `#@` preprocessing, and opt-in
Bio-Formats `Ext.*`, optimizing Layer-A `EDM` and `MaximumFinder` RAM/CPU with `0` new
Layer-A `def`s and adding O(slab)-RAM `apply_tiled(..., out_path=...)` disk streaming,
completing interactive Canvas/Toolbar/ColorPicker/Macro Recorder tools (adding
`RoiManager._get_hex` and `RoiManager._record_add`), and expanding `src/ij/` Jython idioms
(`src/ij/text.py`), vector SVG figures (`build_figure_svg`, `export_figure`, `231 -> 233`
`fijera.api` exports), and `ProvenanceRecorder.to_pipeline_yaml()` brought the
`port_barrier` census to **`395` modules, `9,776` definitions, `62` refusing (`6` whole-body
+ `56` branch)**, with the barrier census at **`1218` built, `1753` refuses, and `10`
unresolved** over `2,981` transcribed methods.

Wave 3 (`batch/wave3-improvements`, 2026-12-28): adding pure Layer-B 3D nuclei/cytoplasm
segmentation (`segment_nuclei_3d`, `segment_cytoplasm_3d`) and serpentine/3D/stage-position
stitching (`order_tiles_grid`, 3D `stitch_grid`, `stitch_stage_positions`), chunk-aligned
Dask (`from_dask`), AnnData `obsm["spatial"]` (`from_anndata`), the cleanroom `SpatialData`
bridge (`ext/spatialdata_bridge.py`: `to_spatialdata`, `from_spatialdata`), the `npe2`
Napari reader/writer plugin (`ext/napari_npe2.py`, `ext/napari.yaml`), `api.py` signature
fixes (`env_vars`, `clock`, calibrated `ImagePlus` `warp_affine_2d`) plus all 8 Wave 3
exports (`233 -> 241` across `42` Layer-B modules and `51` display-free modules), and
opt-in parallel non-Qt Tier-2 `batch-gate` sharding (`BATCH_GATE_WORKERS`) brought the
`port_barrier` census to **`397` modules, `9,859` definitions, `62` refusing (`6` whole-body
+ `56` branch)**, with the barrier census unchanged at **`1218` built, `1753` refuses, and
`10` unresolved** over `2,981` transcribed methods.

`v0.7.0-rc` hardening (`batch/v0.7.0-rc`, 2026-12-28): adding YAML block-scalar parsing in
`ext/pipeline.py` (`+3` defs), lifting `ext/scripting.macro_to_python` strict `spec.check()`
parity from `130/240` to `240/240` (`+24` defs), fixing `src/ij/` (`outline`/`skeletonize`/
batch-mode `IJ.open(path, n)`), expanding CI `mypy`+`numpy` checking to `17` source files,
enforcing `napari.yaml` / `[napari.manifest]` in `verify_wheel()`, adding `AboutBox`
`330x270` bare-install fallback & `SUBTYPE_TEXT` overlay ROIs (`+0` Layer-A defs), and
admitting 4 hardening suites to Tier-1 CI Stage 33 (`440 -> 444` before CI streamlining) brought the RC
`port_barrier` census to **`397` modules, `9,886` definitions, `62` refusing (`6` whole-body
+ `56` branch)**, with the barrier census unchanged at **`1218` built, `1753` refuses, and
`10` unresolved** over `2,981` transcribed methods.

```bash
python tools/port_barrier.py             # barrier verdict per transcribed ij1 method
python tools/port_barrier.py --census    # live module, def, branch-refusal, and whole-body counts
python tools/port_barrier.py --method FileSaver.saveAsTiff   # refusal paths below one method
python tools/silent_arms.py              # live census of named absences in docstrings
```

### Recently retired refusals

Waves 5–10 brought the count from 87 to 83 refusing definitions and from 9 to 8
whole-body refusals. Several supported paths shared a single refusal helper.
[Wave decisions](https://github.com/aseeber/Fijera/blob/main/docs/map/decisions.md)

- Wave 6 added TIFF metadata support for astral Unicode characters using UTF-16
  surrogate pairs, retiring the refusal in `tiff_encoder._metadata_bytes`.
- Wave 6 added AVI 2.0 OpenDML index reading. Wave 7 added offset rollover for AVI1
  files larger than 4 GiB and removed the shared `avi_reader._refuse` helper. That
  removal brought the whole-body count from 9 to 8.
- Wave 7 restored the `FileInfoVirtualStack.init` fallback to `IJ.open` after an
  `OSError` from the TIFF metadata read, retiring its branch refusal.
- Wave 8 added true 16-bit RGB PNG decoding in `awt_image`, preserving both bytes
  of each channel sample.
- Wave 9 retired the `png_writer._palette` refusal on short indexed PNG palettes,
  matching Java ImageIO on the writer path.

- Waves 13–18 (`batch/next-17-18`, ticket 17.4) implemented the JDK 8u322 ZIP64
  boundaries in `ij1.zip_output_stream.ZipOutputStream` (entry count `>= 0xffff`, byte
  offset and size `>= 0xffffffff`) plus the `ZipEntry` setters. That retired its two
  `NotTranscribed` checks, taking refusing definitions from 83 to 81 with the 8
  whole-body refusals unchanged. The same waves fixed TIFF numeric handling
  (`opener.py`) and RGB16 and grayscale PNG parity. Those are fidelity fixes, not
  refusal drops.

- Batch AF (Waves 82–85) retired 6 branch refusals, each verified against headless `jjs`
  on `ij-1.54p.jar`: `Commands.run`, `OverlayCommands.run`, `Selection.run`, `Clipboard.run`,
  `plugin_filter_runner._reset_outside_mask` and `RankFilters.run`. That lowers
  `port_barrier.REFUSING_DEFS` from `81` to `75` (`WHOLE_BODY_REFUSALS` flat at `8`), and
  `ContrastEnhancer._reset_masked` flips `refuses -> built` (`1164/1801/10 -> 1165/1800/10`).

- Wave 116 (`batch/daytime-finish`) retired 3 more refusals (`72 -> 69`, `WHOLE_BODY_REFUSALS`
  `8 -> 7`, branch `64 -> 62`): OpenJDK `GridBagLayout.GetLayoutInfo` pass 3 column-growth
  in `GenericDialog.arrange_grid`, `SaveDialog._replace_file_dialog`, and
  `Recorder.create_macro` Java mode (now delegating to pure `Recorder.create_plugin`).

Earlier retirements include the following.

- `HyperStackMaker.label_hyperstack` (hyperstack label glyphs).
- `Roi.get_group_color` / `Roi.set_group` (ADR 0017 group colours; still `"LUT not found"`
  when the install carries no `Glasbey.lut`).
- `ThresholdToSelection` `COLOR_256`.
- `NewImage.fill_noise_int`.
- `awt_image` PNG/GIF decoding arms: Adam7 interlace, sub-byte and sub-256 palettes, and
  mixed bit depths.
- `Plot.make_high_resolution`.
- `RoiScaler.scaleText` with scaled `TextRoi` magnification.
- `RasterPainter` crisp (non-antialiased) polygon, polyline, and path arms.
- `ScaleBar` non-antialiased drawing and its `{0, 255}^3` corner-RGB overlay arms.

The Wave 45 workflow run passed 248/249 graded steps with the Layer-B
`Auto Threshold` extension installed. Workflow `9.35` is the sole graded refusal.
[Workflow validation](validation.md#results-at-v060)
