"""SCAFFOLDING — ij/Menus.java.

The font size below is a genuine transcription. **The menu table is not.**

ij1 builds its menu bar imperatively in Menus.addMenuBar, with IJ_Props.txt
supplying only submenu contents, labels acting as primary keys in one flat table
(so trailing spaces are load-bearing disambiguators — "Install... " really does
differ from "Install..."), and uppercase letters in the shortcut column meaning
Ctrl+Shift via a keyCode+200 encoding. That is trap #11 in the UI inventory, and
none of it is reproduced here.

What is here is a hand-written table, transcribed from the inventory's submenu
tables rather than from Menus.java, sufficient to put a plausible menu bar on
screen and to measure the menu font. Porting the real mechanism is its own piece
of work; until then, do not cite this table as ij1 behaviour.

Shortcut encoding used below: `^X` = Ctrl+X, `^^X` = Ctrl+Shift+X.
"""

# Menus.java:80 — `private static int defaultFontSize = IJ.isWindows()?15:0;`
# 15 pt on Windows, and 0 (meaning "platform default") everywhere else. ADR 0001
# pins the Windows branch, so 15.
MENU_FONT_SIZE = 15

MENUS = [
    ("File", ["New>", "Open... ^O", "Open Next ^^O", "Open Samples>",
              "Open Recent>", "Import>", "Show Folder>", "-", "Close ^W",
              "Close All ^^W", "Save ^S", "Save As>", "Revert ^^R", "-",
              "Page Setup...", "Print... ^P", "-", "Quit"]),
    ("Edit", ["Undo ^Z", "-", "Cut ^X", "Copy ^C", "Copy to System", "Paste ^V",
              "Paste Control...", "-", "Clear", "Clear Outside", "Fill ^F",
              "Draw ^D", "Invert ^^I", "-", "Selection>", "Options>"]),
    ("Image", ["Type>", "-", "Adjust>", "Show Info... ^I", "Properties... ^^P",
               "Color>", "Stacks>", "Hyperstacks>", "-", "Crop ^^X",
               "Duplicate... ^^D", "Rename...", "Scale... ^E", "Transform>",
               "Zoom>", "Overlay>", "-", "Lookup Tables>"]),
    ("Process", ["Smooth ^^S", "Sharpen", "Find Edges", "Find Maxima...",
                 "Enhance Contrast...", "Noise>", "Shadows>", "Binary>", "Math>",
                 "FFT>", "Filters>", "-", "Batch>", "Image Calculator...",
                 "Subtract Background...", "Repeat Command ^R"]),
    ("Analyze", ["Measure ^M", "Analyze Particles...", "Summarize",
                 "Distribution...", "Label", "Clear Results",
                 "Set Measurements...", "-", "Set Scale...", "Calibrate...",
                 "Histogram ^H", "Plot Profile ^K", "Surface Plot...", "Gels>",
                 "Tools>"]),
    ("Plugins", ["Macros>", "Shortcuts>", "Utilities>", "New>",
                 "Compile and Run...", "Install...  ^^M"]),
    ("Window", ["Show All ^]", "Main Window [enter]", "Put Behind [tab]",
                "Cascade", "Tile", "-"]),
    ("Help", ["ImageJ Website...", "-", "Dev. Resources...", "Macro Functions...",
              "Examples>", "-", "Update ImageJ...", "Release Notes...",
              "Refresh Menus", "-", "About Plugins>", "About ImageJ..."]),
]

SUBMENU_ITEMS = {           # one level down, enough to judge native rendering
    "Type>": ["8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color",
              "RGB Stack", "HSB Stack", "HSB (32-bit)", "Lab Stack"],
    "Lookup Tables>": ["Fire", "Grays", "Ice", "Spectrum", "3-3-2 RGB", "Red",
                       "Green", "Blue", "Cyan", "Magenta", "Yellow", "Red/Green"],
}
