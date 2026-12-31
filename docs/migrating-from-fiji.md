# Migrating from Fiji & ImageJ

Fijera is designed for users who want ImageJ 1.x behavior — its menus, dialogs, macro language, and image math — inside a pure-Python environment with no JVM. It is **not** a drop-in replacement for Fiji's entire bundled plugin ecosystem (such as TrackMate or Bio-Formats).

## Quick Comparison

| Tool | Best When |
| --- | --- |
| **Fiji** | You need bundled Java plugins (TrackMate, Bio-Formats, BigDataViewer, etc.) or exact Java behavior for every command. |
| **pyimagej** | You want to call the real ImageJ2/Fiji JVM from Python. |
| **Fijera** | You want headless `.ijm` macro execution, `ij.*` Python scripting, ImageJ 1.x core math, or cleanroom NumPy bioimaging workflows with **no JVM**. |
| **napari** | You want interactive n-dimensional visualization in Python. Use `api.to_napari_layer()` to pass Fijera images straight to napari. |

## Step 1: Audit Existing `.ijm` Macros with `--doctor`

Before running a legacy macro in batch mode, scan it statically without executing anything:

```bash
fijera --doctor legacy_workflow.ijm --strict
fijera --doctor legacy_workflow.ijm --strict --json
```

`--doctor` checks literal `run("command", "options")` and `open("path")` calls, flags dynamic calls, surfaces unported commands that would raise `NotTranscribed`, and reports missing optional readers (`fijera[formats]` supplies the `.nd2` and `.czi` readers, and `fijera[lif-gpl]` opts in to GPLv3 `readlif` for Leica `.lif` files). Combine with `--ijpath DIR` to include plugins installed in a local ImageJ directory.

## Step 2: Replace Bio-Formats Importer Calls

Fijera does not bundle Bio-Formats, so `run("Bio-Formats Importer", ...)` raises `NotTranscribed`. Install `fijera[formats]` and replace Bio-Formats calls with standard `open()`:

```ijm
// Before (Fiji / Bio-Formats):
run("Bio-Formats Importer", "open=/data/sample.nd2 color_mode=Default view=Hyperstack");

// After (Fijera with pip install "fijera[formats]"):
open("/data/sample.nd2");
```

The same rewrite applies to `.czi` with `[formats]`, `.lif` with
`[lif-gpl]`, and `.ome.zarr` with the base install. Use
`fijera --doctor macro.ijm --rewrite-bioformats --in-place` on a UTF-8 macro
with safe literal importer calls. Data-selecting options such as series or
channel ranges require manual migration. See the [CLI reference](cli-reference.md#rewriting-bio-formats-imports)
for the allowlist and exit codes. From Python, use `api.open_image("/data/sample.nd2")`.

!!! note "Multi-position / multi-scene vendor files"
    For multi-position `.nd2`, multi-scene `.czi`, multi-series `.lif`, or multi-series OME-TIFF containers, inspect available entries with `api.list_scenes(path)` and open one via `api.open_image(path, scene=...)` or `position=...` (by 0-based index or scene name); opening a multi-scene file without a selector raises `ValueError`.

For large TIFF and OME-TIFF stacks, open lazily in O(1) RAM:

```python
from fijera import api

with api.open_image("timelapse.ome.tif", virtual=True) as imp:
    first_plane = api.to_numpy(imp, slice_index=1)
```

## Step 3: Migrate Jython Scripts (`from ij import ...`)

Fijera ships the `ij.*` compatibility facade (`ij`, `ij.process`, `ij.gui`, `ij.io`, `ij.measure`, `ij.plugin`, `ij.plugin.filter`, `ij.plugin.frame`) using ImageJ's camelCase method names, so many Fiji Python scripts run with minimal changes:

```python
from ij import IJ, ImagePlus
from ij.measure import ResultsTable
from ij.plugin import ZProjector
from ij.plugin.filter import GaussianBlur

imp = IJ.createImage("demo", "16-bit black", 64, 64, 3)
proj = ZProjector.run(imp, "max")
GaussianBlur().blurGaussian(proj.getProcessor(), 1.5)
```

Run scripts headlessly with `fijera --batch script.py`, in the built-in Script Editor, or via `api.run_fiji_python(...)` (which supports `#@` SciJava parameter headers and `#@output`).

Key differences from Fiji Jython:

- **Minimal Java imports:** `run_fiji_python()` provides scoped `java.awt.Color` and `java.io.File` shims for common Jython idioms, while `javax.swing.*`, other `java.*` packages, `jarray`, and `JOptionPane` have no counterpart. Replace them with Python stdlib, NumPy arrays, and `GenericDialog`.
- **Zero-copy NumPy bridge:** Every processor exposes `ip.toNumpy()`, sharing memory directly with native `uint8`, `uint16`, and `float32` grayscale buffers.
- **No silent approximations:** Unported ImageJ 1.x methods raise `NotTranscribed` naming the missing Java method or mechanism.
- **Converting macros to Python:** `api.macro_to_python(macro_text)` translates recorded `.ijm` macros into `fijera.api` Python code.

See the [Scripting Guide](scripting.md) for side-by-side examples of mixing `.ijm`, `ij.*`, and `fijera.api`.

## Step 4: Replace Fiji-Only Plugins with Layer-B Equivalents

Fijera does not copy GPL-licensed Fiji plugin Java source. Instead, its cleanroom Layer-B suite (`fijera.api`) covers common workflows analytically validated against closed-form ground truths (see [Validation](validation.md)):

| Fiji Plugin / Workflow | Fijera Layer-B Equivalent (`fijera.api`) |
| --- | --- |
| TrackMate spot detection & linking | `detect_spots`, `link_tracks`, `track_spots` |
| Coloc 2 | `colocalize`, `pearson_r`, `manders_coefficients`, `costes_threshold` |
| DeconvolutionLab (RL / Wiener) | `gaussian_psf`, `airy_psf`, `deconvolve_rl`, `deconvolve_wiener` |
| Grid/Collection Stitching | `stitch_grid`, `estimate_rigid_transform`, `register_rigid_stack` |
| 3D ImageJ Suite / MorphoLibJ | `erode_3d`, `dilate_3d`, `opening_3d`, `closing_3d`, `analyze_morphology_3d`, `analyze_objects_3d` |
| Color Deconvolution (H&E / DAB) | `unmix_stains`, `estimate_stain_vectors_macenko`, `quantify_stain_hscore` |
| Auto Threshold (`fiji.threshold`) | Built into `Image > Adjust > Auto Threshold` (`pyfiji.ext.auto_threshold`, 17 public-domain methods) |
| Trainable Weka Segmentation | `extract_pixel_features_2d`, `extract_pixel_features_3d`, `train_pixel_classifier`, `predict_pixel_labels` |
| AnalyzeSkeleton / Tubeness | `frangi_vesselness`, `tubeness_filter`, `skeletonize_2d`, `analyze_skeleton`, `trace_filament` |
| ThunderSTORM (SMLM) | `localize_emitters`, `merge_blinking_emitters`, `correct_smlm_drift`, `render_superres`, `fourier_ring_correlation` |
| BoneJ (local thickness, MIL, trabecular) | `local_thickness_3d`, `euler_characteristic`, `trabecular_metrics`, `anisotropy_mil` |

Because Layer-B modules are independent cleanroom implementations of published algorithms, numbers are verified analytically rather than guaranteed to match GPL Fiji plugins digit for digit.

## Step 5: Known Scope Boundaries

- **TIFF compression code 7 (JPEG-in-TIFF):** deliberately refused with `NotTranscribed` at every image width rather than interpreting JPEG bytes as raw pixels.
- **JVM script languages:** `.js`, `.bsh`, `.rb`, `.clj`, and `.java` scripts are out of scope and refuse by name.
- **Self-update (`Help > Update ImageJ...`):** marked `NoFaithfulForm` because a Python port does not overwrite `ij.jar`.
- **Unsupported vendor formats:** `.vsi`, `.oir`, `.ndpi`, and `.sld` have no Fijera reader (Imaris `.ims` and generic HDF5 `.h5` files are supported via optional `h5py` in `fijera[science]`).
- **CPU/NumPy execution:** Layer B has no GPU path; very large whole-slide or light-sheet volumes benefit from tiling or virtual stacks.

See [Unbuilt Inventory](unbuilt-inventory.md) for the live list and census commands.
