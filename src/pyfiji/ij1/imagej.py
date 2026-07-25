"""TRANSCRIPTION — ij/ImageJ.java, the main window.

`ij.ImageJ` is an AWT Frame with a BorderLayout: the toolbar in Center, the
status panel in South, and the menu bar attached as the frame's *native* menu
bar. PyFiji's menu bar is drawn by Qt instead — the one knowing divergence
recorded in docs/adr/0002-gui-toolkit.md.
"""

# ImageJ.java:83 — one grey, reused for the frame, the status panel and the
# progress bar's empty state. Not a system colour: a literal.
BACKGROUND = (237, 237, 237)

STATUS_FONT_SIZE = 13     # ImageJ.java:179 — (int)(13*guiScale), so 13 at 1.0
UI_FONT_SIZE = 12         # ImageJ.SansSerif12
