"""PyFiji — a pure-Python reimplementation of ImageJ 1.x with a Fiji-style GUI.

Two layers, and the split is load-bearing:

  pyfiji.ij1   TRANSCRIPTION. ij1 behaviour read from ij1 source, cited line by
               line, importing no GUI toolkit. Testable with no display.
  pyfiji.ui    Qt widgets (PySide6, per docs/adr/0002-gui-toolkit.md) that
               consume the transcription and put it on screen.

They meet at `pyfiji.painter.Painter`.

**Every module opens its docstring with its provenance, before an em dash** —
TRANSCRIPTION, SCAFFOLDING, MEASURED, PORT, or the negative NOT A TRANSCRIPTION
for a module whose target is real but is not ij1's source. Two words are legal
where both are true: `ui/menu.py` opens *"SCAFFOLDING in structure, MEASURED in
content"*. See CONTEXT.md for what each means, and `tests/test_provenance.py`,
which walks this tree and is what makes the convention a rule (#116).

This file and `__main__.py` are the two cited exemptions: the package's front
matter, reproducing nothing, with the reason recorded beside their names there.
"""

__version__ = "0.3.0"
