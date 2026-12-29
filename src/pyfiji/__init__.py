"""Fijera (canonical package `pyfiji`) — pure-Python ImageJ 1.x, headless bioimaging API, and optional Fiji-style GUI.

Users import the public namespace `fijera` (`fijera.api`, `fijera.ext`, `fijera.ij1`,
`fijera.bench_core`, `fijera.ui`, ...) or the Fiji/Jython compatibility package `ij`
(`from ij import IJ, ImagePlus`). `src/pyfiji/` is the canonical backing tree proxied by
`src/fijera/_alias.py` (see `docs/adr/0025-fijera-namespace-and-package-layout.md`).

The architecture splits cleanly across layers, and the boundaries are load-bearing:

  pyfiji.ij1        Layer A (TRANSCRIPTION). ImageJ 1.54p behaviour read from source,
                    cited line by line, importing no GUI toolkit and never importing
                    Layer B (`ext`, `api`, `bench_core`). Testable with no display.
  pyfiji.ext        Layer B (NOT A TRANSCRIPTION). Cleanroom MITNC-1.0 bioimaging,
  pyfiji.api        format I/O, and display-free NumPy/ImagePlus API (ADR 0023).
  pyfiji.bench_core Layer B grading core and v1.0 benchmark contracts (ADR 0024).
  pyfiji.ui         Optional Qt widgets (PySide6-Essentials, ADR 0002 / ADR 0004)
                    that consume the transcription and put it on screen.

Layer A and `pyfiji.ui` meet at `pyfiji.painter.Painter`.

**Every module opens its docstring with its provenance, before an em dash** —
TRANSCRIPTION, SCAFFOLDING, MEASURED, PORT, or the negative NOT A TRANSCRIPTION
for a module whose target is real but is not ij1's source. Two words are legal
where both are true: `ui/menu.py` opens *"SCAFFOLDING in structure, MEASURED in
content"*. See CONTEXT.md for what each means, and `tests/test_provenance.py`,
which walks this tree and is what makes the convention a rule (#116).

This file and `__main__.py` are the two cited exemptions: the package's front
matter, reproducing nothing, with the reason recorded beside their names there.
"""

__version__ = "0.7.0"
