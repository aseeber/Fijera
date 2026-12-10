# Validation: what has been checked against ImageJ, and how

PyFiji's claims rest on measurement rather than on trust, which matters doubly for software written largely by AI agents. This page says what has been verified against ImageJ 1.54p and Fiji 2.14.0 (Layer A) and against exact analytical ground truths and mathematical invariants (Layer B), how it was verified, and where the evidence lives, so you can judge it, and re-run it, yourself.

The figures below are a **snapshot at v0.5.0 (December 2026)**. The commands next to them produce the current numbers.

## How verification works

1. **Transcription with citations.** Layer A (`pyfiji.ij1`) is transcribed from the public-domain ImageJ 1.54p source, and its modules cite the source lines each value comes from. Every module states its provenance on its first line, and `tests/test_provenance.py` enforces that rule.
2. **Reference values measured from a running Fiji.** Expected results come from Fiji itself, never from PyFiji's own code. Instruments under `tools/` drive Fiji and record what it produces as tables under [`docs/wayfinder/`](wayfinder/README.md), and the tests compare PyFiji against them, bit for bit or by digest.
3. **Image readers checked by digest.** Decoded pixels are compared by digest against what Java produces. For example, `tests/test_jdk_decoders.py` holds PyFiji's JPEG, GIF and PNG decoding to the JDK's own output, bit for bit. [ADR 0015](adr/0015-evidence-for-another-implementation.md) explains why a digest, a named version and a discriminating specimen are the standard of evidence.
4. **The GUI is compared by eye.** Menus, toolbars and dialogs are matched to Fiji on Windows, side by side, and the captures are kept in `docs/wayfinder/*.png`. Pixel-exact chrome is deliberately not the target ([ADR 0001](adr/0001-fidelity-target.md)).
5. **Refusing instead of guessing.** Anything not yet ported raises `NotTranscribed`, naming the ImageJ method or mechanism that is missing, rather than returning a plausible but unverified result. [`unbuilt-inventory.md`](unbuilt-inventory.md) explains how to list what is still unbuilt.
6. **Cleanroom Layer-B analytical validation.** Pure-Python bioimaging modules under `pyfiji.ext` ([ADR 0023](adr/0023-layer-b-extensions.md)) are verified against closed-form analytical ground truths, published mathematical invariants, and optional `scipy`/`scikit-image` cross-checks in [`tests/test_layer_b_validation.py`](../tests/test_layer_b_validation.py).

## Results at v0.5.0

| Check | Result | Re-run with |
| --- | --- | --- |
| Live ImageJ 1.x menu surface (`command_survey`) | 423 of 527 drawn rows run (425 registered); 0 remaining `MECHANISM_GAPS`; 90 refusing `def`s across 383 modules | `python tools/command_survey.py --pane pyfiji` |
| Ten end-to-end user workflows ([`workflows/`](../workflows/README.md)) | 248 of 249 graded steps pass (`0 wrong`, `0 error`); the single non-passing step is a deliberate refusal, not a failure | `python workflows/run.py` |
| 240 in-repo regression ImageJ macros ([`benchmarks/`](../benchmarks/README.md)) | All 240 pass the corpus's own checks: expected counts and values, within stated tolerances | `python benchmarks/macro_corpus.py` |
| Pure-IJ1 headless parity subset (`ij-1.54p.jar`) | 13 of those 240 macros (`5.4%`) also run headless in unmodified ImageJ 1.54p; all 83 numeric and string metrics match exactly | `python benchmarks/macro_corpus.py --compare-fiji` (needs a local Fiji install) |
| Display-free Python API benchmark suite (`api_bench`) | All 22 benchmarks pass (`5` core + `17` Layer-B bioimaging), `PySide6` never imported (`621.2 ms` total) | `python benchmarks/api_bench.py --suite all` |
| Layer-B analytical & invariant suite | 10 core analytical suites, one per Layer-B bioimaging module listed below, verified against analytical ground truths; 3 of them additionally cross-checked against `scipy` / `scikit-image`, executed on Ubuntu Python 3.12 CI | `python -m pytest -q tests/test_layer_b_validation.py` |
| JPEG, GIF and PNG decoding against the JDK | All 16 specimens match | `python -m pytest -q tests/test_jdk_decoders.py` |
| Continuous integration | The fast test tier runs on Windows, macOS and Linux, with Python 3.10 and 3.12 | `python -m pytest -q --tier1` ([GitHub Actions](../.github/workflows/ci.yml)) |

Read these rows carefully; the denominators matter more than the percentages.

- **The one non-passing workflow step is `Workflow 9, step 9.35` (`compr/jpeg.tif`).** It is a TIFF written with compression code 7, JPEG-in-TIFF. PyFiji refuses it with `NotTranscribed`, and ImageJ 1.x's own `ij.io.ImageReader` refuses it too, so this is a matched refusal rather than a missing feature. Nothing else in the 249 graded steps is wrong or errors.
- **`13/240 = 5.4%` of the macro corpus is checked against an external oracle.** All 240 macros and their synthetic fixtures were authored in this repository, so "all 240 pass" means each macro reproduces the values its own check expects — a regression test, not independent evidence. Exact agreement with ImageJ itself is established only for the 13 run through unmodified headless `ij-1.54p.jar`.
- **Those 13 are a biased sample, by construction.** They are the macros that avoid `GenericDialog`, `RoiManager` and `TextWindow`, because those are precisely the classes that make unmodified ImageJ 1.x throw `java.awt.HeadlessException` under `-Djava.awt.headless=true`. The external oracle is therefore available only for the simplest, most display-free end of the corpus; the dialog-driven and table-driven macros cannot be cross-checked this way at all.
- **Layer B has no external oracle.** Its 10 analytical suites are checked against closed-form ground truths and published invariants, not against Fiji plugin output.

## Layer-B Analytical & Mathematical-Invariant Validation

10 core analytical suites — one for each of the cleanroom Layer-B bioimaging modules in the table below — are verified in [`tests/test_layer_b_validation.py`](../tests/test_layer_b_validation.py). That denominator is the 10 modules carrying quantitative analysis, not the whole 32-module Layer B: the remaining modules are I/O, conversion and plumbing, covered by their own tests rather than by analytical ground truths. 3 of the 10 additionally run `scipy` / `scikit-image` cross-checks, which skip via `pytest.importorskip` when those libraries are absent and are executed in CI on Ubuntu with Python 3.12:

| Module (`pyfiji.ext.*`) | Analytical Ground Truth / Published Invariant | Acceptance Bound | Measured Result |
| --- | --- | --- | --- |
| `colocalization` | Pearson `r = +1`, `-1`, `0` (affine & orthogonal sinusoids); exact Manders `M1`/`M2`, Coloc 2 `tM1`/`tM2`, joint-threshold `tM1`/`tM2`; Li ICQ `±0.5` bounds & `~0` independent; Costes auto-threshold & `costes_significance` | `|err| <= 1e-12` (Pearson/Manders/ICQ); `p >= 0.95` puncta vs `< 0.95` noise | PASS (exact to `1e-12`; `p >= 0.95` on puncta, `< 0.95` on random noise) |
| `tracking` | Subpixel Gaussian spot centroid recovery; constant-velocity trajectory + 1-frame blink gap closing (`max_gap_frames=1`); exact ballistic `MSD(lag) = (v * dt * lag)^2` | centroid `< 0.1 px`; speed `< 0.15 px/f`; MSD `rtol=1e-10` | PASS (exact single merged track; MSD matches closed form to `1e-10`) |
| `deconvolution` | RL peak sharpening (`> 2.5x`) & FWHM reduction on Gaussian-blurred delta; total flux conservation; TV background noise suppression; high-SNR Wiener RMSE reduction (`< 0.25x` blurred) | flux `rel <= 1%`; Wiener RMSE `< 0.25x` | PASS (all 4 invariants hold) |
| `smlm` | Noiseless Gaussian localization (`lsq`, `wlsq`, `mle`); Poisson Monte-Carlo RMSE vs the Mortensen CRLB (MLE branch) and the Thompson expression (LSQ branch); 1-off-frame blink merging; RCC linear drift recovery; FRC resolution sanity | noiseless `< 0.05 px`; Monte-Carlo RMSE in `[0.8, 1.4]x` the branch's CRLB; reported uncertainty in `[0.85, 1.25]x` the observed RMSE; RCC RMSE `< 0.15 px` | PASS (`lsq`/`wlsq`/`mle` exact; both CRLB branches inside band; RCC `< 0.15 px`; finite FRC) |
| `morphometry` | Exact Euler-Poincaré characteristic (`chi=1` disk/ball, `chi=0` annulus/torus, `chi=2` 6-conn spherical shell, `chi=3` 3 disjoint balls); `local_thickness_2d` (disk `2R`, strip `W`); `local_thickness_3d` (sphere `2R`); fractal box-counting dimension (`~1.0` line vs `2.0` filled square) | exact integer `chi`; diameter within grid quantization; FD `[0.9, 1.15]` vs `[1.95, 2.05]` | PASS (all 6 Euler topologies exact; 2D/3D diameters & FD verified) |
| `pathology` | Beer-Lambert OD <-> RGB round-trip; Ruifrok-Johnston H&E unmixing concentration recovery; Macenko SVD stain vector angular error; exact clinical H-score in `[0, 300]` (`0/1+/2+/3+`) | RGB round-trip `<= 1` LSB; Macenko `< 5 deg`; H-score exact `150.0` | PASS (H-score exact to `1e-9`; Macenko angular error `< 5 deg`) |
| `optical_flow` | Subpixel uniform shift recovery via LK, multi-scale pyramid, and PIV on aperiodic texture; exact `flow_kinematics` (`div=0, curl=0` translation; `div=2c` dilation; `curl=2w` rigid rotation) | shift error `< 0.15 px`; kinematics `atol=1e-12` | PASS (LK, pyramid, PIV all `< 0.15 px`; div/curl exact to `1e-12`) |
| `fourier` | Exact B3-spline *à trous* wavelet reconstruction; single-exponential FLIM phasors on universal semicircle `(g - 0.5)^2 + s^2 = 0.25` (`tau = 1.0, 2.5, 5.0 ns`); smooth TIE quantitative phase retrieval; directional Fourier destriping | *à trous* `atol=1e-12`; phasor `|err| < 0.01`; TIE `r > 0.995`, rel err `< 8%`; stripe SD `< 0.25x` | PASS (exact telescoping sum; universal semicircle & TIE verified) |
| `timeseries` | Exponential photobleaching recovery; exact prestimulus `compute_dff`; AR(1) calcium spike recovery (`deconvolve_calcium_ar1`); lagged cross-correlation exact lag recovery (`correlate_traces`) | bleach drift `< 2%`; dF/F0 `atol=1e-12`; top-3 spike frames exact; exact integer lag | PASS (drift `0.00%`; exact spike frames `[15, 50, 80]`; exact lag `+4/-4`) |
| `spectral` | NNLS spectral unmixing recovery; single-exponential FRAP `tau` & mobile fraction recovery; exact acceptor-photobleaching FRET efficiency `E = 1 - I_pre / I_post` | NNLS `atol=1e-2`, RMS `< 1e-4`; FRAP `tau` & MF `< 1%`; FRET `atol=1e-12` | PASS (all 3 spectral assays exact within tolerances) |

## Known differences

- **The look is matched by eye, not pixel for pixel**, to Fiji on Windows. On macOS and Linux PyFiji draws the same Windows-style widgets inside the operating system's own window frames.
- **Not everything is ported.** Unported commands, options and branches refuse with `NotTranscribed`.
- **Fiji's bundled plugins are not included.** Only ImageJ 1.x itself and PyFiji's own Python extensions are.
- **Speed differs.** On the 13-macro parity subset, PyFiji took 641 ms against 293 ms for ImageJ inside an already-running JVM, and 1,305 ms for ImageJ including JVM start-up. These were measured on 2026-11-24 on Windows 11; see [`benchmarks/README.md`](../benchmarks/README.md).

## Found a difference?

Please open a **Differs from Fiji** issue with the input, Fiji's result and PyFiji's result. A side-by-side comparison is the most useful report this project can get.
