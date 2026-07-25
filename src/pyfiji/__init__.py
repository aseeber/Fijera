"""PyFiji — a pure-Python ImageJ/Fiji with an identical GUI.

Two layers, and the split is load-bearing:

  pyfiji.ij1   TRANSCRIPTION. ij1 behaviour read from ij1 source, cited line by
               line, importing no GUI toolkit. Testable with no display.
  pyfiji.ui    Qt widgets (PySide6, per docs/adr/0002-gui-toolkit.md) that
               consume the transcription and put it on screen.

They meet at `pyfiji.painter.Painter`. Every module docstring declares itself
TRANSCRIPTION or SCAFFOLDING; see CONTEXT.md for what those mean.
"""

__version__ = "0.0.1"
