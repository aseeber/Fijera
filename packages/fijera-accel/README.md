# fijera-accel

Optional pure-C11 native accelerator sibling package for Fijera's sequential Layer-A
ImageJ 1.54p kernels. Version `0.2.0` exports `API_VERSION = 2` and `CAPABILITIES`,
a tuple of capability names (`bicubic_nan_tie`, `checked_bounds`, `outliers_f32`).

## Properties

- **Zero NumPy C-API dependency:** accesses array memory exclusively through Python's
  PEP 3118 buffer protocol (`PyObject_GetBuffer`), so a wheel builds cleanly against any
  NumPy version.
- **0-ULP / byte-identical fidelity:** compiled with strict IEEE-754 semantics
  (`/fp:precise` on MSVC, `-ffp-contract=off -fno-fast-math` on GCC/Clang) and explicit
  Java/IJ1 operation ordering so every kernel matches the pure-Python reference bit-for-bit.
- **GIL-free compute loops:** releases the GIL (`Py_BEGIN_ALLOW_THREADS` /
  `Py_END_ALLOW_THREADS`) around all inner compute loops.
- **Automatic fallback & parity toggle:** Fijera automatically uses compatible kernels
  from the legacy `0.1.0` package (native API v1) and falls back when a kernel is
  unavailable or requires a newer native API. `FIJERA_NO_ACCEL=1` disables the
  `fijera-accel` C11 kernels. SciPy fast paths, including `scipy.ndimage` median
  filtering and Layer-B operations, still run when SciPy is installed and the
  operation supports them.
- **Macro JIT:** Fijera automatically compiles eligible macro code independently of
  the native wheel. Set `FIJERA_NO_MACRO_JIT=1` to use normal macro interpretation.
  Run `fijera --info --json` for the `"acceleration"` diagnostics.

## Included Kernels

| Kernel | Fijera Layer-A Target |
| --- | --- |
| `jpeg_encode_scan` | `pyfiji.ij1.jpeg_image_writer` |
| `edm_float` | `pyfiji.ij1.edm` |
| `maxfinder_analyze_and_mark`, `maxfinder_cleanup_maxima`, `maxfinder_process_level`, `maxfinder_watershed_segment`, `maxfinder_cleanup_extra_lines` | `pyfiji.ij1.maximum_finder` |
| `flood_fill_4`, `flood_fill_8`, `flood_fill_particle` | `pyfiji.ij1.flood_filler` |
| `binary_thin_pass`, `binary_skeletonize_loop` | `pyfiji.ij1.binary_processor` |
| `composite_render_u16`, `composite_render_u8` | `pyfiji.ij1.composite_image` |
| `convolve_float_2d` | `pyfiji.ij1.convolver` |
| `gaussian_blur_lines` | `pyfiji.ij1.gaussian_blur` |
| `rank_filter_2d` | `pyfiji.ij1.rank_filters` |
| `line_slide_parabola`, `filter1d_parabola` | `pyfiji.ij1.background_subtracter` |
| `bicubic_resample` | `pyfiji.ij1.image_processor` |
| `fht_dfht3_rows` | `pyfiji.ij1.fht` |
| `stats_histogram_ordered` | `pyfiji.ij1.image_statistics` |

## Building and Installing

Once the release wheels are published on PyPI, install the optional C11
companion on a supported Python and operating system with
`pip install fijera-accel`. Source installs from an sdist or a local
checkout require a C11 compiler. The companion has no pure-Python build
fallback. Core Fijera continues to run without `fijera-accel`.

From the repository root, install the companion from source.

```bash
uv pip install --no-deps packages/fijera-accel
```

Disable the wheel's C11 kernels at runtime for differential parity testing.

```bash
FIJERA_NO_ACCEL=1 pytest tests/test_fijera_accel.py
```
