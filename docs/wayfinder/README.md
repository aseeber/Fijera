# docs/wayfinder — the evidence archive

This folder is where PyFiji keeps its evidence: what was measured from a running Fiji, what
was read in ImageJ 1.x source, and what was decided because of it. It is a lab notebook, not
user documentation — for that, start at the [top-level README](../../README.md),
[`docs/python-api.md`](../python-api.md) or [`docs/plugins.md`](../plugins.md).

## What is in it

- **Notes (`*.md`)** — one per investigation. Nearly every note links back to the GitHub issue
  it came from, so the issue holds the discussion and the note holds the result.
- **Measurement tables (`*.tsv`)** — values taken from the reference install, Fiji 2.14.0 with
  ImageJ 1.54p. Tests compare PyFiji's output against them, bit for bit or by digest.
- **Captures (`*.png`)** — Fiji and PyFiji drawn side by side, for checking the GUI pixel by
  pixel (for example [`toolbar-pyfiji-vs-fiji.png`](toolbar-pyfiji-vs-fiji.png)).
- **Specimens** — small sample files the readers are tested on:
  [`tiff-specimens/`](tiff-specimens/), [`jdk-specimens/`](jdk-specimens/) and
  [`avi-reader-specimens/`](avi-reader-specimens/).
- **[`ij-fixture/`](ij-fixture/README.md)** — a minimal ImageJ directory (plugins, LUTs, a
  startup macro) for `--ijpath`, so plugin discovery can be tried without Fiji installed:
  `python -m pyfiji --ijpath docs/wayfinder/ij-fixture`.
- **[`smfret-reference/`](smfret-reference/README.md)** — the output of the smFRETanalyzer
  Java plugin, the reference a third-party plugin port is checked against.

## How to use it

Search rather than browse: `git grep` for a menu command, an ImageJ class or an issue number
finds the note and the table that answer it. Files are named after what they measure, such
as `import-quirks.tsv` or `affine-fit.md`.

Before taking new measurements against a reference Fiji, read
[`docs/agents/measuring.md`](../agents/measuring.md).
