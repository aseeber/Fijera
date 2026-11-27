# Validation: what has been checked against ImageJ, and how

PyFiji's claims rest on measurement rather than on trust, which matters doubly for software written largely by AI agents. This page says what has been verified against ImageJ 1.54p and Fiji 2.14.0, how it was verified, and where the evidence lives, so you can judge it, and re-run it, yourself.

The figures below are a **snapshot at v0.4.0 (November 2026)**. The commands next to them produce the current numbers.

## How verification works

1. **Transcription with citations.** Layer A (`pyfiji.ij1`) is transcribed from the public-domain ImageJ 1.54p source, and its modules cite the source lines each value comes from. Every module states its provenance on its first line, and `tests/test_provenance.py` enforces that rule.
2. **Reference values measured from a running Fiji.** Expected results come from Fiji itself, never from PyFiji's own code. Instruments under `tools/` drive Fiji and record what it produces as tables under [`docs/wayfinder/`](wayfinder/README.md), and the tests compare PyFiji against them, bit for bit or by digest.
3. **Image readers checked by digest.** Decoded pixels are compared by digest against what Java produces. For example, `tests/test_jdk_decoders.py` holds PyFiji's JPEG, GIF and PNG decoding to the JDK's own output, bit for bit. [ADR 0015](adr/0015-evidence-for-another-implementation.md) explains why a digest, a named version and a discriminating specimen are the standard of evidence.
4. **The GUI is compared by eye.** Menus, toolbars and dialogs are matched to Fiji on Windows, side by side, and the captures are kept in `docs/wayfinder/*.png`. Pixel-exact chrome is deliberately not the target ([ADR 0001](adr/0001-fidelity-target.md)).
5. **Refusing instead of guessing.** Anything not yet ported raises `NotTranscribed`, naming the ImageJ method or mechanism that is missing, rather than returning a plausible but unverified result. [`unbuilt-inventory.md`](unbuilt-inventory.md) explains how to list what is still unbuilt.

## Results at v0.4.0

| Check | Result | Re-run with |
| --- | --- | --- |
| Live ImageJ 1.x menu surface (`command_survey`) | 420 of 424 rows run; 0 remaining `MECHANISM_GAPS` | `python tools/command_survey.py --pane pyfiji` |
| Ten end-to-end user workflows ([`workflows/`](../workflows/README.md)) | 248 of 249 graded steps pass | `python workflows/run.py` |
| 70 community ImageJ macros ([`benchmarks/`](../benchmarks/README.md)) | All 70 pass the corpus's own checks: expected counts and values, within stated tolerances | `python benchmarks/macro_corpus.py` |
| The same macros against headless ImageJ 1.54p | 13 of the 70 also run headless in unmodified ImageJ. On those 13, all 83 numeric and string results match exactly | `python benchmarks/macro_corpus.py --compare-fiji` (needs a local Fiji install) |
| JPEG, GIF and PNG decoding against the JDK | All 16 specimens match | `python -m pytest -q tests/test_jdk_decoders.py` |
| Continuous integration | The fast test tier runs on Windows, macOS and Linux, with Python 3.10 and 3.12 | `python -m pytest -q --tier1` ([GitHub Actions](../.github/workflows/ci.yml)) |

Read the macro rows carefully. "All 70 pass" means each macro reproduces the values its check expects. Exact agreement with ImageJ itself is established for the 13 that unmodified ImageJ can also run headless.

## Known differences

- **The look is matched by eye, not pixel for pixel**, to Fiji on Windows. On macOS and Linux PyFiji draws the same Windows-style widgets inside the operating system's own window frames.
- **Not everything is ported.** Unported commands, options and branches refuse with `NotTranscribed`.
- **Fiji's bundled plugins are not included.** Only ImageJ 1.x itself and PyFiji's own Python extensions are.
- **Speed differs.** On the 13-macro parity subset, PyFiji took 641 ms against 293 ms for ImageJ inside an already-running JVM, and 1,305 ms for ImageJ including JVM start-up. These were measured on 2026-11-24 on Windows 11; see [`benchmarks/README.md`](../benchmarks/README.md).

## Found a difference?

Please open a **Differs from Fiji** issue with the input, Fiji's result and PyFiji's result. A side-by-side comparison is the most useful report this project can get.
