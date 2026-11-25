# PyFiji Unbuilt & Refusal Inventory

PyFiji transcribes ImageJ 1.x (`ij.*`) faithfully and refuses honestly with
`NotTranscribed` (or `NeedsMechanism` / `NotBuilt` / `NoFaithfulForm`) wherever a
mechanism, branch, or platform feature has not been transcribed. Rather than guessing or
silently returning wrong pixels, unbuilt paths fail by naming what is missing.

Because PyFiji's code and refusal tables move with every batch, run the live census tools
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
`Plugins > Macros > Startup Macros...` now run in `Editor` as of Batch 11):

| Menu path | Label | Class | Missing mechanism / ruling |
| --- | --- | --- | --- |
| `Plugins > Install... ` | `Install... ` | `PluginInstaller` | Writable plugins directory ruling (`docs/adr/0017-menu-row-sources.md`, `tools/write_census.py`) |
| `Image > Overlay > Labels...` | `Labels...` | `OverlayLabels` | Overlay label properties (`drawLabels`, `drawNames`, `drawBackgrounds`, `labelColor`, `labelFont`), declined in ADR 0007 §6 |
| `File > Print...` | `Print...` | `filter.Printer` | Platform print job (`java.awt.print.PrinterJob`) |
| `Plugins > Utilities > Threads` | `Threads` | `ThreadLister` | `java.lang.ThreadGroup` tree (`getPriority` has no Python counterpart) |

### Registered `NotBuilt` rows

(`Edit > Options > Memory & Threads...` (`ij.plugin.Memory`) now runs as of Batch 11.)

- Shown on the menu bar:
  - `Plugins > Compile and Run...` (`ij.plugin.Compiler`)
- Registered in `executer.COMMANDS` with no menu row on the bar (networked sample images):
  - `Bridge (174K)` (`ij.plugin.URLOpener("bridge.gif")`)
  - `Lena (68K)` (`ij.plugin.URLOpener("lena-std.tif")`)

### Transcribed classes whose default click arm still refuses (`an unbuilt arm`)

(`Edit > Options > Arrow Tool...` (`ArrowToolOptions`) default click now runs via
`Toolbar.setTool` / `setTool2` as of Batch 11.)

- `File > Save As > AVI... ` (`filter.AVI_Writer`): `AVI_Writer.write_image` handles
  uncompressed AVI output, while compressed PNG/JPEG frame encoding and
  composite/hyperstack/overlay rendering refuse by name.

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

These items are intentionally out of scope for PyFiji or refused to match ImageJ 1.x /
Fiji boundaries:

- **`Help > Update ImageJ...` (`executer.NO_FAITHFUL_FORM`, `NoFaithfulForm`)**:
  `ij.plugin.ImageJ_Updater` downloads and overwrites `ij.jar`, which has no faithful
  counterpart in a Python port.
- **Non-Python / JVM script engines (`executer.SCRIPT_LANGUAGES`)**:
  `.js` (JavaScript), `.bsh` (BeanShell), `.rb` (Ruby / JRuby), `.clj` (Clojure),
  `.java` (Java compiler), and `.py` Jython scripts (`Python (Jython) interpreter`)
  refuse by name.
- **Undeclared `plugins/*.py` Jython files (ADR 0020)**:
  Under [ADR 0020](adr/0020-python-plugin-contract.md) and [docs/plugins.md](plugins.md),
  PyFiji plugins must live in a subdirectory under `plugins/` with a `pyfiji.config`
  manifest. Bare or undeclared `.py` files under `plugins/` are treated as Fiji Jython
  scripts and are deliberately not imported or executed; they continue to refuse by name.
- **TIFF compression 7 (JPEG-in-TIFF)**:
  `src/pyfiji/ij1/opener.py` refuses TIFF compression code 7 (`workflow 9.35 compr/jpeg.tif`),
  matching ImageJ 1.x's `ImageReader`, which handles PackBits, LZW, and Deflate only.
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

Many transcribed classes support their primary workflows while still raising
`NotTranscribed` on unreached or secondary branches (or documenting unreached arms in
module docstrings). Rather than pinning static per-method counts in prose—which go stale
whenever a brief lands or retires a refusal—inspect the live call graph and docstring
censuses directly:

```bash
python tools/port_barrier.py             # barrier verdict per transcribed ij1 method
python tools/port_barrier.py --census    # live module, def, branch-refusal, and whole-body counts
python tools/port_barrier.py --method FileSaver.saveAsTiff   # refusal paths below one method
python tools/silent_arms.py              # live census of named absences in docstrings
```

On the automated workflow suite (`workflows/run.py`) with Layer-B extensions installed
(`pyfiji.ext.auto_threshold.install()`), the only remaining miss outside `needs-network`
and `ungraded` window steps is the deliberate TIFF compression 7 non-goal documented in
Section 2 above:

1. **Workflow `9.35`**: `compr/jpeg.tif` (TIFF compression 7, refused by `opener.py` just like `ImageReader.java`)
