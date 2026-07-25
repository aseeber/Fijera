"""NOT A TRANSCRIPTION — the one module here that guesses.

ij1 asks AWT for logical font families, and AWT maps them to whatever physical
face the platform supplies. Menus.java:1699 asks for `"SanSerif"` — misspelled,
so it never matches `SansSerif` and silently falls back to `Dialog`. The physical
faces below are therefore *stand-ins chosen by eye*, not values read from ij1.

Pinning the real faces is PyFiji issue #9, "Pin the concrete font faces". Until
it resolves, treat both constants as provisional and do not cite them as ij1
behaviour.

Font *sizes* are genuine transcriptions and live with the class that sets them:
MENU_FONT_SIZE in menus.py, STATUS_FONT_SIZE and UI_FONT_SIZE in imagej.py.
"""

MENU_FONT_FAMILY = "MS Sans Serif"   # closest stand-in for AWT's Dialog on Win
UI_FONT_FAMILY = "Arial"             # SansSerif -> Arial on Windows JDKs
