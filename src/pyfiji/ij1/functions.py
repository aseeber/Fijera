"""TRANSCRIPTION — ij/macro/Functions.java, the macro language's built-in library.

8,471 lines in ij1 and the largest class in `ij/macro/`. This is the **core's** slice of
it plus `macros/InvertAllLuts.txt`'s: the twelve one-argument math functions, the four
two-argument ones, `getPixel`, `newArray`, the four string members a number has to go
through to be printed, and the eight `Image ▸ Color ▸ Invert LUTs` calls — `requires`,
`getDimensions`, `getLut`, `setLut`, `updateDisplay`, `is`, `Stack` and `Property`. Every
other built-in is refused **by its own name**, so a macro that reaches one says which one.

THE SECOND SLICE ARRIVED AS AN ARGUMENT GRAMMAR AND NOT AS EIGHT FUNCTIONS
===========================================================================
[#586](https://github.com/aseeber/PyFiji/issues/586)'s eight built-ins needed three
argument shapes the core had never parsed, and the shapes are more of the work than the
bodies: `getVariable` (`:537-551`) is the **out-parameter**, which is how
`getDimensions(w,h,c,s,f)` writes five names the macro never declared; `getArrayVariable`
(`:570-578`) is the same thing minus the index arm, because `getLut(r,g,b)` replaces each
array rather than writing into one; and `getArray`/`getNumericArray` (`:597-650`) is the
read side with the logical-size truncation on it. Five of the eight built-ins use nothing
but these.

THE SPLIT IS BY RETURN TYPE AND THE PARSER MADE IT, NOT THIS CLASS
===================================================================
`Symbol.get_function_type` reads a built-in's id band, so `sin` is a `NUMERIC_FUNCTION`
token before the interpreter has looked at anything, and the five dispatchers below —
`do_function`, `get_function_value`, `get_string_function`, `get_array_function`,
`get_variable_function` — are reached from five different places in `Interpreter`. A
built-in cannot be added to the wrong one: the band decides.

EVERY BUILT-IN PARSES ITS OWN ARGUMENTS, AND THE HELPERS ARE THE GRAMMAR
========================================================================
There is no argument list. `math:408` is `getArg()`, which is `(`, an expression, `)`;
`math2:427-428` is `getFirstArg()` then `getLastArg()`, which is `(`, an expression, `,`,
an expression, `)`. So an arity error is a punctuation error, and a built-in with optional
arguments — `indexOf`, `substring` — decides by **peeking at the next token** mid-parse.
That is why the helpers are a public part of this class rather than a convenience:
`Interpreter.get_numeric_string_function` calls four of them directly.

`round` IS `Math.floor(arg + 0.5)` AND NOT `Math.round`
========================================================
`:415`. The two differ at a negative half: `round(-2.5)` is **-2** here, `Math.round(-2.5)`
is -2 as well, and Python's `round(-2.5)` is -2 by banker's rounding but `round(-1.5)` is
-2 where this is -1. Three rules, two of which agree on the case a spot check picks.
`round_half`, `round_neghalf`, `round_2half` and `round_neg2half` are the four committed
rows that separate them.

WHAT IS NOT HERE

NOT TRANSCRIBED
---------------
* **Every built-in outside the list above** — about 380 of them, refused through
  `_refuse(identifier)`, which names the function by the spelling a macro used.
* **`Dialog` and `Table` member inventories** — `Functions.DIALOG_MEMBERS_ABSENT` and
  `Functions.TABLE_MEMBERS_ABSENT` are empty (`()`); all members of `doDialog` and
  `doTable` are wired.
* **`saveSettings` / `restoreSettings` fields** — `Functions.SETTINGS_ABSENT` is empty
  (`()`); all thirty-four statics are wired via `_settings_pairs` (backed by
  `prefs.point_auto_measure` and session-scoped `_SESSION_SETTINGS`).
* **`setOption` arms** — `Functions.OPTIONS_ABSENT` is empty (`()`); all forty-one
  arms of `setOption` are wired (`_SESSION_OPTIONS` backs the session-scoped flags).
* **`Stack`'s six ortho-view members** — named in `Functions.STACK_MEMBERS_ABSENT` and
  refused one by one, so a macro reaching the ortho views says which member it wanted.
  A name ij1 does not have at all is `:5423`'s `Unrecognized Stack function` instead,
  which is the distinction a fall-through would have lost.
* ~~**`CompositeImage.getChannelLut` and `setChannelLut`**~~ — built on `CompositeImage`
  for `getLut` (`:1994-1995`) and `setLut` (`:2035-2036`).
* **`getImage`'s window guard** (`:911-912`) — `imp.getWindow()==null && IJ.getInstance()
  !=null && !isBatchMode() && getTempCurrentImage()==null` throws `MACRO_CANCELED`. Three
  of the four conjuncts have no counterpart in this port and the fourth is always false
  on the path `ImageMath.applyMacro` takes, which installs a temp current image at `:234`.
* **`getProcessor`'s latch**, half paid by
  [#612](https://github.com/aseeber/PyFiji/issues/612). `globalColor`, `globalValue` and
  `globalLineWidth` are fields now (`setLineWidth` writes `globalLineWidth` as of B26-3),
  and `_drawing_color` is `:929-934`'s chain read as a value; what is still absent is the
  *latching* — ADR 0007's `Plane` is frozen, so drawing colour and line width are passed
  per call rather than left on a processor.
* **`defaultImp`/`defaultIP` caching, `writer`, `resultsPending`,
  `unUpdatedTable` and `plot`** — the state `Interpreter.finishUp` tears down, named
  absent there as well. `resetImage` and `fontSet` left this list at #612: the first is
  built as the one statement of it this port can have and the second is a real field.
  `roiManager` is built as of B5-2 via `roi_manager()`.

THE THIRD SLICE IS ONE BUILT-IN AND NINE THAT CARRY IT
=======================================================
[#596](https://github.com/aseeber/PyFiji/issues/596) added `macros/MeasureStack.txt`'s ten,
and `run` is the one that matters: `do_run` is the edge from this class to
`ij1/executer.py` and to `ij.Macro`'s options protocol, so every menu row of this port is
now reachable from a macro. The other nine are what one real macro needs around it —
`exit`, `getVoxelSize`, `nSlices`, `setSlice`, `saveSettings`, `restoreSettings`,
`setOption`, `Dialog` and `Table`.

**`saveSettings`/`restoreSettings` is the pair that makes a macro's `setOption` temporary**,
and it is why `macros/MeasureStack.txt` can turn the `Stack position` measurement bit on
for seventeen measurements and leave the session's own word where it found it.

THE FIFTH SLICE IS A DRAWING BLOCK AND IT HAS NO PASSENGERS
===========================================================
[#612](https://github.com/aseeber/PyFiji/issues/612) added `macros/ShowAllLuts.txt`'s
twelve — `getList`, `selectWindow`, `setForegroundColor`, `setBackgroundColor`,
`setColor`, `makeRectangle`, `drawString`, `setBatchMode`, `setJustification`, `setFont`,
`newImage` and `rename` — and the slice is **exactly** the bill, where #604's was fifteen
ids for twelve because three shared an ij1 `case`. Each of these has a `case` of its own.

**Four of the twelve are one unit and the unit is a state block.** `setColor`, `setFont`,
`setJustification` and `drawString` are useless apart: ij1 keeps the drawing state on the
processor `getProcessor()` latches and ADR 0007 has no processor, so the state is fields
on this object (`globalColor`, `font`, `justification`, `antialiasedText`) and
`drawString` passes all four to `image_processor.draw_string` as arguments. That is the
whole architectural content of the slice.

**What it cost outside this file**: `Toolbar.setForegroundColor`/`setBackgroundColor` and
their two value forms, `Colors.toColor`, `IJ.setForegroundColor`/`setBackgroundColor`/
`makeRectangle`/`selectWindow(String)`/`getLuts`, `Menus.getImageJMenu`,
`ImagePlus.setRoi` and `Roi.isDrawingTool`, and **the whole of `Interpreter`'s batch-mode
image table** — which paid four named absences in `window_manager.py` and `image_plus.py`
at once and uncovered a flag this port had built twice.

[#578](https://github.com/aseeber/PyFiji/issues/578),
[#586](https://github.com/aseeber/PyFiji/issues/586),
[#596](https://github.com/aseeber/PyFiji/issues/596),
[#604](https://github.com/aseeber/PyFiji/issues/604) and
[#612](https://github.com/aseeber/PyFiji/issues/612). Findings in
`docs/wayfinder/macro-language.md`.
"""
from __future__ import annotations

import math
import os
import re
import sys

from pyfiji.ij1 import java_math, macro_constants as mc
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.variable import Variable

#: `:200-203` and `:205` — the two bands `math` and `math2` serve. Written as sets rather
#: than as `case` fall-through because that is what the fall-through *is*.
_MATH1 = frozenset((mc.ABS, mc.COS, mc.EXP, mc.FLOOR, mc.LOG, mc.ROUND, mc.SIN, mc.SQRT,
                    mc.TAN, mc.ATAN, mc.ASIN, mc.ACOS))
_MATH2 = frozenset((mc.MAX_OF, mc.MIN_OF, mc.POW, mc.ATAN2))

#: `:8314-8351`'s switch, as `variable-function id -> the member names that answer a
#: string`. Transcribed whole although every one of the six receivers is refused, because
#: `Interpreter.is_string` calls it during **parsing** — before any of them would have had
#: the chance to refuse — so a missing entry changes how a statement is read rather than
#: what it answers.
_STRING_MEMBERS = {
    mc.TABLE: frozenset(("getString", "title", "headings", "allHeadings")),
    mc.ROI: frozenset(("getStrokeColor", "getDefaultColor", "getFillColor", "getName",
                       "getProperty", "getProperties", "getGroupNames", "getType")),
    mc.PROPERTY: frozenset(("getProperty", "getProperties", "get", "getInfo", "getList",
                            "getSliceLabel", "getDicomTag")),
    mc.ROI_MANAGER2: frozenset(("getName",)),
    mc.IMAGE: frozenset(("title", "name")),
    mc.COLOR: frozenset(("foreground", "background", "toString", "wavelengthToColor")),
}


#: `Functions.getColor`'s thirteen names (`:654-679`), mapped to the `java.awt.Color`
#: constants ij1 returns. **Not `ij.plugin.Colors`' table** — that one is eleven names and
#: knows none of `darkgray`, `lightgray` or `pink`; see `Functions.get_color`.
#:
#: The three that are not what a reader guesses are `orange` (`255,200,0`, not the web
#: `255,165,0`), `pink` (`255,175,175`) and the greys, which are 64/128/192 rather than
#: anything derived from each other. `java.awt.Color`'s own constants, spelled out because
#: there is no `java.awt` here to read them from.
#: [#612](https://github.com/aseeber/PyFiji/issues/612).
_AWT_COLORS = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 255, 0), "blue": (0, 0, 255), "cyan": (0, 255, 255),
    "darkgray": (64, 64, 64), "gray": (128, 128, 128), "lightgray": (192, 192, 192),
    "magenta": (255, 0, 255), "orange": (255, 200, 0), "yellow": (255, 255, 0),
    "pink": (255, 175, 175),
}

#: `java.awt.Font`'s style bits as the atlas spells them. `setFont` accumulates `BOLD`
#: (1) and `ITALIC` (2) with `+=` (`:3195-3196`), so the four combinations are 0..3 — and
#: `src/pyfiji/ij1/glyph_pixels.txt` measures **two** of them, which is why the other two
#: are names `image_processor.draw_string` will refuse by rather than an error here. The
#: measurer is not the refuser (`image_processor.py:4675-4676`), and that rule applies to
#: a style exactly as it does to a size.
_FONT_STYLES = ("PLAIN", "BOLD", "ITALIC", "BOLDITALIC")


#: `macro_constants.NUMERIC_FUNCTIONS` ("roiManager", 1048).
_ROI_MANAGER = 1048

#: Test/UI seam for `is("caps lock")` (`Functions.getCapsLockState`, `Functions.java:4908-4914`).
#: When `None`, Windows queries `GetKeyState(VK_CAPS_LOCK)` (`0x14 & 1`) and non-Windows returns `False`.
caps_lock_listener = None


def _get_caps_lock_state() -> bool:
    """`Functions.getCapsLockState()`, `Functions.java:4908-4914`."""
    if caps_lock_listener is not None:
        return bool(caps_lock_listener())
    if sys.platform == "win32":
        try:
            import ctypes

            return bool(ctypes.windll.user32.GetKeyState(0x14) & 1)
        except Exception:
            return False
    return False


#: Batch 26 (`B26-3`) built-in IDs present in `macro_constants` tables without module constants.
_INVERT = 301
_RESET_THRESHOLD = 306
_DO_WAND = 309
_SET_TOOL = 312
_MOVE_TO = 319
_LINE_TO = 320
_DRAW_LINE = 321
_SNAPSHOT = 333
_RESET = 334
_FILL = 335
_CHANGE_VALUES = 338
_GET_HISTOGRAM = 345
_GET_BOUNDING_RECT = 347
_GET_COORDINATES = 350
_SETUP_UNDO = 361
_GET_MIN_AND_MAX = 367
_SAVE = 372
_GET_BOUNDS = 375
_FILL_RECT = 376
_SET_VOXEL_SIZE = 380
_GET_DATE_AND_TIME = 382
_SET_METADATA = 383
_CALCULATOR = 384
_SET_RGB_WEIGHTS = 385
_SET_SELECTION_NAME = 387
_DRAW_RECT = 388
_DRAW_OVAL = 389
_FILL_OVAL = 390
_SET_SELECTION_LOC = 393
_TO_SCALED = 400
_TO_UNSCALED = 401
_RANDOM = 1016
_GET_ID = 1024
_SELECTION_TYPE = 1026
_IS_ACTIVE = 1029
_IS_NAN = 1037
_CALIBRATE = 1045
_SELECTION_CONTAINS = 1057
_GET_METADATA = 2018
_SELECTION_NAME = 2020
_GET_VERSION = 2021

#: Batch 27 (`B27-3`) built-in IDs present in `macro_constants` tables without module constants.
_BEEP = 304
_AUTO_UPDATE = 323
_SET_PASTE_MODE = 326
_DO_COMMAND = 327
_MAKE_SELECTION = 352
_FLOOD_FILL = 378
_MAKE_POINT = 396
_MAKE_ELLIPSE = 398
_GET_INFO = 2007
_GET_IMAGE_INFO = 2010
_RUN_MACRO = 2013

#: Batch 28 (`B28-2`) built-in IDs present in `macro_constants` tables without module constants.
_SHOW_MESSAGE = 330
_SET_LOCATION = 341
_GET_CURSOR_LOC = 342
_GET_LINE = 343
_SHOW_MESSAGE_WITH_CANCEL = 351
_SET_Z_COORDINATE = 358
_SET_KEY_DOWN = 364
_RESTORE_PREVIOUS_TOOL = 379
_GET_LOCATION_AND_SIZE = 381
_SHOW_TEXT = 392
_WAIT_FOR_USER = 395
_MAKE_TEXT = 397
_GET_DISPLAYED_AREA = 399
_MAKE_ARROW = 402
_MAKE_ROTATED_RECTANGLE = 403
_GET_NUMBER = 1019
_GET_BOOLEAN = 1033
_GET_ZOOM = 1038
_IS_KEY_DOWN = 1041
_SCREEN_WIDTH = 1043
_SCREEN_HEIGHT = 1044
_TOOL_ID = 1049
_GET_STRING_WIDTH = 1054
_EVAL = 2014

#: Batch 29 (`B29-2`) built-in IDs present in `macro_constants` tables without module constants.
_FIT = 1055
_PLOT = 1058

#: Batch 30 (`B30-3`) built-in IDs present in `macro_constants` tables without module constants.
_DUMP = 318
_DEBUG = 2028
_GET_FONT_LIST = 3004
_NEW_MENU = 3005

#: Batch 35 (`B35-3`) built-in ID present in `macro_constants` without a module constant.
_EXEC = 2026

#: Deterministic cross-platform font families returned by `getFontList()` when no platform
#: font-enumeration listener is installed on `text.available_font_families_listener`.
_STANDARD_FONT_FAMILIES = (
    "Arial",
    "Courier New",
    "DejaVu Sans",
    "DejaVu Sans Mono",
    "DejaVu Serif",
    "Dialog",
    "DialogInput",
    "Helvetica",
    "Liberation Mono",
    "Liberation Sans",
    "Liberation Serif",
    "Monospaced",
    "SansSerif",
    "Serif",
    "Times New Roman",
)

#: Session registry of menu tool definitions registered by `newMenu(name, items)`.
_MENU_REGISTRY: dict[str, list[str]] = {}

#: Session boolean toggles backing pure preference/session `setOption` arms.
_SESSION_OPTIONS: dict[str, bool] = {
    "supportmacroundo": False,                                    # Prefs.java:189
    "mousewheel": True,                                           # Prefs.java:201
    "setijmenubar": False,                                        # Prefs.java:170
    "disablepopupmenu": False,
    "openusingplugins": False,
    "queuemacros": False,
    "monospaced": False,
}

#: Session fallbacks for `saveSettings()` / `restoreSettings()` fields lacking standalone stores.
_SESSION_SETTINGS: dict[str, object] = {
    "usePointerCursor": False,
    "divideByZeroValue": float("inf"),
    "interpolateScaledImages": False,
    "requireControlKey": False,
    "subPixelResolution": False,
}


def get_session_option(name: str) -> bool | None:
    """Return the session-scoped boolean flag for `setOption`, or `None` if unset."""
    return _SESSION_OPTIONS.get(name.lower())


def reset_session_settings() -> None:
    """Restore session-scoped `saveSettings`/`restoreSettings` fallbacks to IJ1 defaults."""
    _SESSION_SETTINGS["usePointerCursor"] = False
    _SESSION_SETTINGS["divideByZeroValue"] = float("inf")
    _SESSION_SETTINGS["interpolateScaledImages"] = False
    _SESSION_SETTINGS["requireControlKey"] = False
    _SESSION_SETTINGS["subPixelResolution"] = False


def reset_session_options() -> None:
    """Restore session-scoped `setOption` toggles to their IJ1 defaults (for test isolation)."""
    _SESSION_OPTIONS["supportmacroundo"] = False
    _SESSION_OPTIONS["mousewheel"] = True
    _SESSION_OPTIONS["setijmenubar"] = False
    _SESSION_OPTIONS["disablepopupmenu"] = False
    _SESSION_OPTIONS["openusingplugins"] = False
    _SESSION_OPTIONS["queuemacros"] = False
    _SESSION_OPTIONS["monospaced"] = False
    reset_session_settings()


def get_registered_menus() -> dict[str, list[str]]:
    """Return a shallow copy of menu definitions registered via `newMenu`."""
    return {name: list(items) for name, items in _MENU_REGISTRY.items()}

#: Headless-safe in-process string clipboard backing `String.copy` / `String.copyResults` /
#: `String.paste` when no Qt `clipboard.system_clipboard` text writer is installed.
_STRING_CLIPBOARD: str = ""
_STRING_CLIPBOARD_LOCAL: bool = False


def _copy_string_to_clipboard(text: str) -> None:
    """Store `text` in the macro string clipboard without requiring Qt."""
    global _STRING_CLIPBOARD, _STRING_CLIPBOARD_LOCAL
    from pyfiji.ij1 import clipboard

    _STRING_CLIPBOARD = str(text)
    clipboard._text_clipboard = _STRING_CLIPBOARD
    board = clipboard.system_clipboard
    if board is not None and hasattr(board, "publish_text"):
        board.publish_text(_STRING_CLIPBOARD)
        _STRING_CLIPBOARD_LOCAL = False
    elif board is not None and hasattr(board, "set_text"):
        board.set_text(_STRING_CLIPBOARD)
        _STRING_CLIPBOARD_LOCAL = False
    else:
        _STRING_CLIPBOARD_LOCAL = board is not None


def _paste_string_from_clipboard() -> str:
    """Return text from `clipboard.system_clipboard` if installed, else `_STRING_CLIPBOARD`."""
    from pyfiji.ij1 import clipboard

    board = clipboard.system_clipboard
    if board is not None and not _STRING_CLIPBOARD_LOCAL:
        contents = board.contents()
        if contents is not None and contents[0] == "text" and contents[1] is not None:
            return str(contents[1])
    if clipboard._text_clipboard is not None and not _STRING_CLIPBOARD:
        return clipboard._text_clipboard
    return _STRING_CLIPBOARD

#: Every built-in id the five dispatchers below answer, as **data**.
#:
#: Written out because a dispatcher is an `if` chain and an `if` chain cannot be asked a
#: question: *which built-ins does this port have?* is what every refusal sentence in
#: `ij1/simple_commands.py` is a count of, and the only honest way to write one of those
#: counts is to derive it. `tests/test_macro_language.py` tokenizes each `macros/*.txt`
#: ij1 ships, partitions its function symbols against this set, and asserts that the
#: sentence names exactly the difference — so a built-in landing here re-reads four
#: refusals without anyone having to remember them.
#:
#: And the set is checked **against the chains** rather than trusted: every dispatcher
#: reaches `_refuse` before it touches the interpreter, so an id outside this set raises
#: `NotTranscribed` from a stub and an id inside it does not. Two-way, which is the shape
#: `docs/agents/testing-instruments.md` asks a declaration to have.
BUILT_IDS = frozenset(
    (mc.GET_PIXEL, *_MATH1, *_MATH2,
       mc.IS, mc.STACK, mc.NSLICES, mc.INDEX_OF, mc.STARTS_WITH, mc.ENDS_WITH,
       mc.PARSE_INT,
       mc.D2S, mc.SUBSTRING, mc.TO_LOWER_CASE, mc.TO_UPPER_CASE, mc.DIALOG,
       mc.GET_STRING, mc.GET_DIRECTORY, mc.GET_DIR, mc.GET_ARGUMENT, mc.FILE,
       mc.NEW_ARRAY, mc.SPLIT, mc.GET_FILE_LIST, mc.GET_LIST,
       mc.PROPERTY, mc.TABLE,
       mc.REQUIRES, mc.UPDATE_DISPLAY, mc.GET_LUT, mc.SET_LUT, mc.GET_DIMENSIONS,
       mc.RUN, mc.EXIT, mc.GET_VOXEL_SIZE, mc.SAVE_SETTINGS, mc.RESTORE_SETTINGS,
       mc.SET_SLICE, mc.SET_OPTION,
       mc.PRINT, mc.WRITE, mc.SHOW_STATUS, mc.SHOW_PROGRESS,
       # [#612](https://github.com/aseeber/PyFiji/issues/612)'s eleven. With `GET_LIST`
       # on the array line above they are `macros/ShowAllLuts.txt`'s whole bill of
       # twelve, and **there are no passengers**: #604's slice was fifteen ids for a bill
       # of twelve because three shared an ij1 `case` with a billed name, and not one of
       # these twelve does — each has a `case` of its own (`Functions.java:101`, `:110`,
       # `:111`, `:112`, `:116`, `:125`, `:150`, `:151`, `:160`, `:164`, `:168`, `:302`).
       # So this slice is the bill exactly, which has not happened before and is a
       # property of ij1's switch rather than of the ticket.
       mc.SELECT_WINDOW, mc.SET_FOREGROUND_COLOR, mc.SET_BACKGROUND_COLOR,
       mc.SET_COLOR, mc.MAKE_RECTANGLE, mc.DRAW_STRING, mc.SET_BATCH_MODE,
       mc.SET_JUSTIFICATION, mc.SET_FONT, mc.NEW_IMAGE, mc.RENAME,
       _ROI_MANAGER,
       # Batch 6 (B6-1): 15 built-ins for strings, math, list, wait, time & IJ.*
       mc.WAIT, mc.MATH, mc.GET_TIME, mc.LENGTH_OF, mc.CHAR_CODE_AT,
       mc.PARSE_FLOAT, mc.MATCHES, mc.TO_HEX, mc.TO_BINARY, mc.FROM_CHAR_CODE,
       mc.TO_STRING, mc.REPLACE, mc.STRING, mc.LIST, mc.IJ_CALL,
       # Batch 6 (B6-2): Array.*, Results (*Result*), and remaining Table.*/File.*
       mc.ARRAY_FUNC, mc.SET_RESULT, mc.UPDATE_RESULTS, mc.GET_RESULT,
       mc.GET_RESULTS_COUNT, mc.NRESULTS, mc.GET_RESULT_LABEL,
       mc.GET_RESULT_STRING,
       # Batch 6 (B6-3): Image, Pixels, ROIs, Thresholds, File I/O & Overlay.*
       mc.RESET_MIN_MAX, mc.SET_MIN_MAX, mc.SET_THRESHOLD, mc.MAKE_LINE,
       mc.MAKE_OVAL, mc.PUT_PIXEL, mc.SET_PIXEL, mc.SELECT_IMAGE,
       mc.GET_STATISTICS, mc.GET_PIXEL_SIZE, mc.OPEN, mc.CLOSE, mc.SAVE_AS,
       mc.SET_AUTO_THRESHOLD, mc.GET_RAW_STATISTICS, mc.MAKE_POLYGON,
       mc.GET_WIDTH, mc.GET_HEIGHT, mc.NIMAGES, mc.IS_OPEN,
       mc.GET_SLICE_NUMBER, mc.GET_VALUE, mc.OVERLAY, mc.GET_TITLE,
       # Batch 15 (B15-3): Top real-world IJ1 macro built-ins from corpus
       mc.BIT_DEPTH, mc.GET_THRESHOLD, mc.LAST_INDEX_OF,
       # Batch 17 (B17-1): getProfile() array built-in
       mc.GET_PROFILE,
       # Batch 26 (B26-3): high-frequency core macro built-ins
       _GET_ID, _SELECTION_TYPE, _IS_ACTIVE, _IS_NAN, _RANDOM, _CALIBRATE,
       _SELECTION_CONTAINS,
       mc.TRIM, mc.CHARAT, _GET_VERSION, _SELECTION_NAME, _GET_METADATA,
       _RESET_THRESHOLD, _INVERT, _FILL, _DO_WAND, mc.SET_LINE_WIDTH,
       _SET_TOOL, _GET_MIN_AND_MAX, _GET_BOUNDS, _GET_BOUNDING_RECT,
       _GET_COORDINATES, _SET_SELECTION_NAME, _SET_SELECTION_LOC,
       _SET_VOXEL_SIZE, _TO_SCALED, _TO_UNSCALED, _SET_METADATA, _SAVE,
       _CALCULATOR, _GET_HISTOGRAM, _GET_DATE_AND_TIME, _SET_RGB_WEIGHTS,
       _SNAPSHOT, _RESET, _SETUP_UNDO, _CHANGE_VALUES, _DRAW_LINE, _MOVE_TO,
       _LINE_TO, _DRAW_RECT, _FILL_RECT, _DRAW_OVAL, _FILL_OVAL,
       # Batch 27 (B27-3): Roi.*, RoiManager.*, Image.*, Color.* & remaining core built-ins
       mc.ROI, mc.ROI_MANAGER2, mc.IMAGE, mc.COLOR,
       _BEEP, _AUTO_UPDATE, _SET_PASTE_MODE, _DO_COMMAND, _MAKE_SELECTION,
       _FLOOD_FILL, _MAKE_POINT, _MAKE_ELLIPSE,
       _GET_INFO, _GET_IMAGE_INFO, _RUN_MACRO,
       # Batch 28 (B28-2): remaining core macro built-ins & eval
       _SHOW_MESSAGE, _SET_LOCATION, _GET_CURSOR_LOC, _GET_LINE,
       _SHOW_MESSAGE_WITH_CANCEL, _SET_Z_COORDINATE, _SET_KEY_DOWN,
       _RESTORE_PREVIOUS_TOOL, _GET_LOCATION_AND_SIZE, _SHOW_TEXT,
       _WAIT_FOR_USER, _MAKE_TEXT, _GET_DISPLAYED_AREA, _MAKE_ARROW,
       _MAKE_ROTATED_RECTANGLE, _GET_NUMBER, _GET_BOOLEAN, _GET_ZOOM,
       _IS_KEY_DOWN, _SCREEN_WIDTH, _SCREEN_HEIGHT, _TOOL_ID,
       _GET_STRING_WIDTH, _EVAL,
       # Batch 29 (B29-2): Fit.* and Plot.* macro namespaces
       _FIT, _PLOT,
       # Batch 30 (B30-3): dump, getFontList, newMenu, debug
       _DUMP, _DEBUG, _GET_FONT_LIST, _NEW_MENU,
       # Batch 35 (B35-3): call, exec
       mc.CALL, _EXEC,
       # Batch 36 (B36-6): Ext.* macro extensions
       mc.EXT))


class Functions:
    """`:30-8471`, sliced to the core."""

    #: `doMath` (`:339-405`), `doString` (`:4957-4995`), `doList` (`:5710-5797`),
    #: `doIJ` (`:6667-6700`) built vs. absent member inventories (B6-1).
    MATH_MEMBERS = (
        "min", "max", "pow", "atan2", "constrain", "map",
        "ceil", "abs", "cos", "exp", "floor", "log", "log10", "round",
        "sin", "sqr", "sqrt", "tan", "atan", "asin", "acos", "erf",
        "toRadians", "toDegrees",
    )
    MATH_MEMBERS_ABSENT = ()
    STRING_MEMBERS = (
        "append", "copy", "copyResults", "getResultsHeadings", "paste",
        "resetBuffer", "buffer", "show", "join", "trim", "pad", "format",
        "setFontSize",
    )
    STRING_MEMBERS_ABSENT = ()
    LIST_MEMBERS = (
        "get", "getValue", "set", "add", "put", "clear", "reset",
        "setList", "getList", "size", "getSize", "setMeasurements",
        "setCommands", "indexOf", "fromArrays", "toArrays",
    )
    LIST_MEMBERS_ABSENT = ()
    IJ_MEMBERS = (
        "pad", "deleteRows", "log", "freeMemory", "currentMemory",
        "maxMemory", "getToolName", "redirectErrorMessages", "renameResults",
        "getFullVersion", "checksum",
    )
    IJ_MEMBERS_ABSENT = ()
    ARRAY_MEMBERS = (
        "copy", "trim", "sort", "rankPositions", "getStatistics",
        "sequence", "getSequence", "fill", "reverse", "invert",
        "concat", "slice", "print", "resample", "findMaxima", "findMinima",
        "show", "fourier", "getVertexAngles", "rotate",
        "deleteValue", "delete", "deleteIndex", "filter",
    )
    ARRAY_MEMBERS_ABSENT = ()

    def __init__(self, interp, pgm):
        self.interp = interp
        self.pgm = pgm
        #: `:80` — `true` unless `setOption("ExpandableArrays", false)`, and the setter is
        #: refused, so it cannot be false. It is a field and not a constant because
        #: `Interpreter.do_array_element_assignment:950` reads it to decide whether an
        #: out-of-range write grows the array or errors, and a reader of that line should
        #: find the flag rather than a `True`.
        self.expandableArrays = True
        #: `:76` — set by every built-in that changes what a window would show and read by
        #: `update_display` alone. It is a **field and not a local** because the two are in
        #: different built-ins: `setLut:2040` clears it after redrawing, so
        #: `updateDisplay()` on the next line is a no-op, and `macros/InvertAllLuts.txt:42`
        #: is exactly that line. A port without the flag would redraw twice per click and
        #: no committed cell could tell.
        self.updateNeeded = False
        #: `:59` — `private GenericDialog gd`, the one dialog `Dialog.create` builds and
        #: every other `Dialog` member reads. An instance field, so two macros do not share
        #: a dialog; see `do_dialog`.
        self.gd = None
        #: `GenericDialog.windowIDs` / `windowTitles` (`GenericDialog.java:415-432`) cached
        #: per `Dialog.create` for `Dialog.addImageChoice` / `Dialog.getImageChoice`.
        self._gd_window_ids: list[int] | None = None
        self._gd_window_titles: list[str] | None = None
        #: `:2913` — `boolean saveSettingsCalled`, and `:2890-2912`'s thirty-four fields
        #: collapsed into one dict keyed by ij1's own field names. `_settings_pairs` is the
        #: declaration of which of the thirty-four this port has.
        self.saveSettingsCalled = False
        self._settings = {}
        #: `:66-68` — `globalColor`, `globalValue` and `globalLineWidth`, the three fields
        #: `getProcessor:924-936` latches onto a processor. `setColor` writes the first
        #: two, `setLineWidth` the third, and `setForegroundColor` clears the first two
        #: (`:741-742`). **Null and NaN are not the same "unset"**: a null colour falls
        #: through to `globalValue` and a NaN value falls through to the toolbar's
        #: foreground, so the three-way `else if` chain at `:929-934` is an ordering and
        #: not a lookup. See `_drawing_color`.
        self.globalColor = None
        self.globalValue = float("nan")
        #: Per-image latched fill state (`ImageProcessor.fillColorSet` + `setColor`/`setValue`,
        #: `Functions.java:771-772, 789-790, 801-816`), cleared on the active image by
        #: `setForegroundColor` (`Toolbar.java:954`). Keyed by `imp.id`.
        self._image_fill_state: dict[int, tuple[str, object]] = {}
        #: Written by `setLineWidth` (`:330-337`), and preserved across
        #: `setForegroundColor` (`:722-724`, `:739-740`). Drawing built-ins pass
        #: `max(globalLineWidth, 1)` to `image_processor` rather than latching onto a
        #: processor (`Plane` is frozen under ADR 0007).
        self.globalLineWidth = 0
        #: `:1186` — `Random ran` for `random()` / `random("gaussian")` / `random("seed", s)`.
        self.ran = None
        #: Per-(image id, slice) pixel snapshots for `snapshot()` / `reset()`.
        self._snapshots = {}
        #: Per-image pen cursor `(cx, cy)` for `moveTo()` / `lineTo()` / `drawLine()`.
        self._pen_pos = {}
        #: `:70-73` — the text state `setFont`, `setJustification` and `drawString` share.
        #: `font` is `(family, style, size)` where ij1 has a `java.awt.Font`;
        #: `image_processor.draw_string` takes those three apart again, so the tuple is
        #: the argument list rather than an object.
        self.font = None
        #: `:71` — **`false` means "the processor has not been told yet"**, and `setFont`
        #: sets it rather than clearing it (`:1122`). `resetImage` puts it back to false
        #: (`:921`), so every built-in that switches images re-applies the font. The flag
        #: is why `setFont(ip)` is idempotent across a loop of `drawString` calls on one
        #: image and is not across two.
        self.fontSet = False
        #: `:72` — `ImageProcessor.LEFT_JUSTIFY`, and `setJustification` is its only writer.
        self.justification = 0
        #: `:73` — written by `setFont` (`:3188`, `:3192`, `:3198-3199`) and read by
        #: `drawString` (`:1111`) and nothing else.
        self.antialiasedText = False
        #: `:74` — `setFont`'s `"nonscal"` style word. Read by `TextRoi` sizing in ij1 and
        #: by nothing in this port; carried because `setFont` writes it.
        self.nonScalableText = False
        #: `:28` — `boolean autoUpdate = true`, flipped by `autoUpdate(bool)` (`:123`).
        #: `update_and_draw` reads it to decide whether drawing built-ins redraw immediately
        #: or defer via `updateNeeded = True`.
        self.autoUpdate = True
        #: `:58` — `RoiManager roiManager`, set during batch-mode `roiManager(...)` calls.
        self.roiManager = None
        #: `:37` — modifier flags checked by `roiManager("select", index)`.
        self.shiftKeyDown = False
        self.altKeyDown = False
        #: `:45`, `:47` — `StringBuffer buffer` and `Properties props` (`String.*` / `List.*`).
        self.buffer = None
        self.props = None
        #: `:44`, `:51-52`, `:57` — Results/Table tracking (`setResult`, `updateResults`, `Table.*`).
        self.resultsPending = False
        self.unUpdatedTable = None
        self.currentTable = None
        #: `:64-65` — `offscreenOverlay` and `overlayClipboard` (`Overlay.*`).
        self.offscreenOverlay = None
        self.overlayClipboard = None
        #: `:43` — `PrintWriter writer` (`File.open`, `print(f, s)`, `File.close`).
        self.writer = None
        #: `:89` — `boolean waitForCompletion = true`, toggled by `setOption("waitForCompletion", b)`.
        self.waitForCompletion = True
        #: `:62` — `(imp, stack_slice_1based)` set by `setZCoordinate` (`:1014`) and cleared
        #: by `get_image()` / `reset_image()`.
        self._default_ip = None
        #: `:36`, `:48-50` — `Plot plot`, `CurveFitter fitter`, `showFitDialog`, `logFitResults`.
        self.plot = None
        self.fitter = None
        self.showFitDialog = False
        self.logFitResults = False
        #: `Program.menus` / session menu tool definitions (`Functions.java:4842-4844`)
        #: and debugger mode (`Debugger.java:5-6`).
        self.menus: dict[str, list[str]] = {}
        self.debug_mode: int = 0
        self.sessionOptions: dict[str, bool] = _SESSION_OPTIONS

    # -- the five dispatchers ------------------------------------------------------------

    def get_function_value(self, identifier: int) -> float:
        """`getFunctionValue`, `:196-249` — the `NUMERIC_FUNCTION` band."""
        from pyfiji.ij1 import (
            macro_builtins_array_table as arr_tbl,
            macro_builtins_image_io as img_io,
            macro_builtins_str_math as str_math,
        )

        if identifier == mc.GET_PIXEL:
            return self.get_pixel()
        if identifier in _MATH1:
            return self.math(identifier)
        if identifier == mc.MATH:
            return str_math.do_math(self)                         # :204
        if identifier in _MATH2:
            return self.math2(identifier)
        if identifier == mc.GET_TIME:
            return str_math.get_time(self)                        # :206
        if identifier == mc.GET_WIDTH:
            return img_io.get_width(self)                         # :207
        if identifier == mc.GET_HEIGHT:
            return img_io.get_height(self)                        # :208
        if identifier in (mc.GET_RESULTS_COUNT, mc.NRESULTS):
            return arr_tbl.get_results_count(self)                # :210
        if identifier == mc.GET_RESULT:
            return arr_tbl.get_result(self)                       # :211
        if identifier == mc.IS:
            return self.is_()
        if identifier == mc.STACK:
            return self.do_stack()
        if identifier == mc.NIMAGES:
            return img_io.get_image_count(self)                   # :213
        if identifier == mc.NSLICES:
            return self.get_stack_size()                          # :214
        if identifier == mc.LENGTH_OF:
            return str_math.length_of(self)                       # :215
        if identifier == mc.BIT_DEPTH:
            return img_io.bit_depth(self)                         # :217
        if identifier == mc.IS_OPEN:
            return img_io.is_open(self)                           # :219
        if identifier == mc.INDEX_OF:
            # **`indexOf(null)` and not `indexOf()`** (`:221`): the `null` is the *string
            # to search*, and passing it is what tells `index_of` to read its own first
            # argument out of the parentheses rather than take the receiver of a
            # `s.indexOf(t)` member call. The method has had both callers since #578 and
            # only the member one was reachable; this is the top-level spelling, which is
            # the one `macros/Search.txt:86` uses.
            return self.index_of(None)                            # :221
        if identifier == mc.LAST_INDEX_OF:
            return str_math.last_index_of(self, None)             # :222
        if identifier == mc.CHAR_CODE_AT:
            return str_math.char_code_at(self)                    # :223
        if identifier in (mc.STARTS_WITH, mc.ENDS_WITH):
            return self.starts_with_ends_with(identifier)         # :225
        if identifier == mc.PARSE_FLOAT:
            return _parse_double(self.get_string_arg())           # :228
        if identifier == mc.PARSE_INT:
            return self.parse_int()                               # :229
        if identifier == mc.GET_SLICE_NUMBER:
            return img_io.get_slice_number(self)                  # :231
        if identifier == _ROI_MANAGER:
            return self.roi_manager()                             # :234
        if identifier == mc.GET_VALUE:
            return img_io.get_value(self)                         # :237
        if identifier == mc.MATCHES:
            return self.matches(None)                             # :239
        if identifier == mc.OVERLAY:
            return img_io.do_overlay(self)                        # :242
        if identifier == _RANDOM:
            return str_math.random_(self)                         # :209
        if identifier == _GET_ID:
            return img_io.get_image_id(self)                      # :216
        if identifier == _SELECTION_TYPE:
            return img_io.selection_type(self)                    # :218
        if identifier == _IS_ACTIVE:
            return img_io.is_active(self)                         # :220
        if identifier == _IS_NAN:
            return 1.0 if math.isnan(self.get_arg()) else 0.0     # :226
        if identifier == _CALIBRATE:
            return float(self.get_image().calibration.get_c_value(self.get_arg()))  # :233
        if identifier == _SELECTION_CONTAINS:
            return img_io.selection_contains(self)                # :243
        if identifier in (_GET_NUMBER, _GET_BOOLEAN, _GET_ZOOM, _IS_KEY_DOWN,
                          _SCREEN_WIDTH, _SCREEN_HEIGHT, _TOOL_ID, _GET_STRING_WIDTH):
            from pyfiji.ij1 import macro_builtins_ui_misc as ui_misc

            if identifier == _GET_NUMBER:
                return ui_misc.get_number(self)                   # :212
            if identifier == _GET_BOOLEAN:
                return ui_misc.get_boolean(self)                  # :224
            if identifier == _GET_ZOOM:
                return ui_misc.get_zoom(self)                     # :227
            if identifier == _IS_KEY_DOWN:
                return ui_misc.is_key_down(self)                  # :230
            if identifier in (_SCREEN_WIDTH, _SCREEN_HEIGHT):
                return ui_misc.get_screen_dimension(
                    self, identifier == _SCREEN_WIDTH)            # :232
            if identifier == _TOOL_ID:
                return ui_misc.tool_id(self)                      # :235
            return ui_misc.get_string_width(self)                 # :240
        if identifier in (_FIT, _PLOT):
            from pyfiji.ij1 import macro_builtins_fit_plot as fit_plot

            if identifier == _FIT:
                return fit_plot.do_fit(self)                      # :241
            return fit_plot.do_plot(self)                         # :244
        self._refuse(identifier, "a numeric built-in")
        return 0.0

    def get_string_function(self, identifier: int) -> str:
        """`getStringFunction`, `:251-…` — the `STRING_FUNCTION` band."""
        from pyfiji.ij1 import (
            macro_builtins_array_table as arr_tbl,
            macro_builtins_image_io as img_io,
            macro_builtins_str_math as str_math,
        )

        if identifier == mc.D2S:
            return self.d2s()
        if identifier == mc.TO_HEX:
            return str_math.to_base_string(self, 16)              # :255
        if identifier == mc.TO_BINARY:
            return str_math.to_base_string(self, 2)               # :256
        if identifier == mc.GET_TITLE:
            return img_io.get_title(self)                         # :257
        if identifier == mc.SUBSTRING:
            return self.substring(None)
        if identifier == mc.FROM_CHAR_CODE:
            return str_math.from_char_code(self)                  # :260
        if identifier == mc.TO_LOWER_CASE:
            from pyfiji.ij1.interpreter import _to_lower_us

            return _to_lower_us(self.get_string_arg())
        if identifier == mc.TO_UPPER_CASE:
            from pyfiji.ij1.interpreter import _to_upper_us

            return _to_upper_us(self.get_string_arg())
        if identifier == mc.TO_STRING:
            return str_math.do_to_string(self)                    # :269
        if identifier == mc.REPLACE:
            return self.replace(None)                             # :270
        if identifier == mc.DIALOG:
            return self.do_dialog()                               # :271
        if identifier == mc.GET_STRING:
            return self.get_string_dialog()                       # :258
        if identifier in (mc.GET_DIRECTORY, mc.GET_DIR):
            # One arm for two names (`:263`), which is the whole of `getDir`: it is a
            # second spelling of `getDirectory` and not a second function.
            return self.get_directory()                           # :263
        if identifier == mc.GET_ARGUMENT:
            # `:264` is the entire built-in — three statements on one line, and the
            # `null`-to-`""` is ij1's, not a convenience. `macros/Search.txt:10` reads it
            # into `arg` and `:11` compares against `""`, so a `None` here would make that
            # comparison false on the very call that has no argument.
            self.interp.get_parens()                              # :264
            return self.interp.argument if self.interp.argument is not None else ""
        if identifier == mc.FILE:
            return self.do_file()                                 # :273
        if identifier == mc.GET_RESULT_LABEL:
            return arr_tbl.get_result_label(self)                 # :276
        if identifier == mc.STRING:
            return self.do_string()                               # :278
        if identifier == mc.LIST:
            return str_math.do_list(self)                         # :281
        if identifier == mc.IJ_CALL:
            return self.do_ij()                                   # :283
        if identifier == mc.GET_RESULT_STRING:
            return arr_tbl.get_result_string(self)                # :284
        if identifier == _GET_METADATA:
            return img_io.get_metadata(self)                      # :272
        if identifier == _SELECTION_NAME:
            return img_io.selection_name(self)                    # :274
        if identifier == _GET_VERSION:
            return str_math.get_version(self)                     # :275
        if identifier == mc.TRIM:
            return str_math.trim_(self)                           # :285
        if identifier == mc.CHARAT:
            # 1.54p has no free `charAt(s, i)`: `getStringFunction` has no `CHARAT`
            # case, so it lands in `default` (`:286-288`). Only the method form
            # `s.charAt(i)` exists (`Interpreter.java:1749`, `:2000-2004`).
            self.interp.error("String function expected")         # :288
            return ""                                             # :287
        if identifier == _GET_INFO:
            return img_io.get_info(self)                          # :261
        if identifier == _GET_IMAGE_INFO:
            return img_io.get_image_info(self)                    # :262
        if identifier == _RUN_MACRO:
            return img_io.run_macro(self)                         # :267
        if identifier == _EVAL:
            from pyfiji.ij1 import macro_builtins_ui_misc as ui_misc

            return ui_misc.eval_macro(self)                       # :268
        if identifier == _DEBUG:
            return self.debug()                                   # :282
        if identifier == mc.CALL:
            return self.call()                                    # :265
        if identifier == mc.EXT:
            return self.do_ext()                                  # :279
        if identifier == _EXEC:
            return self.do_exec()                                 # :279
        self._refuse(identifier, "a string built-in")
        return ""

    def get_array_function(self, identifier: int):
        """`getArrayFunction` — the `ARRAY_FUNCTION` band."""
        if identifier == mc.GET_PROFILE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            return img_io.get_profile(self)                       # :296
        if identifier == mc.NEW_ARRAY:
            return self.new_array()
        if identifier == mc.SPLIT:
            return self.split()                                   # :298
        if identifier == mc.GET_FILE_LIST:
            return self.get_file_list()                           # :299
        if identifier == _GET_FONT_LIST:
            return self.get_font_list()                           # :300
        if identifier == _NEW_MENU:
            return self.new_menu()                                # :301
        if identifier == mc.GET_LIST:
            return self.get_list()                                # :302
        if identifier == mc.ARRAY_FUNC:
            from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

            return arr_tbl.do_array(self)                         # :303
        self._refuse(identifier, "an array built-in")
        return []

    def get_variable_function(self, identifier: int) -> Variable:
        """`getVariableFunction`, `:313-328` — `Table`, `Roi`, `RoiManager`, `Property`,
        `Image` and `Color`.

        **`:324-325` is the whole reason a void member is legal as a statement.** Every
        one of these six dispatchers may answer `null` — `Property.set` does — and this
        method turns a `null` into `new Variable(Double.NaN)` before any caller sees it.
        Without that line `Interpreter.getFactor:1647-1650` would raise *"No return value"*
        on `Property.set("k","v");`, because a statement that starts with a
        `VARIABLE_FUNCTION` goes through `doStatement`'s **print** arm (`:327-339`) and so
        through `getStringTerm` and `getStringExpression` into `getFactor`. The NaN then
        reaches `doStatement:337`'s `!s.equals("NaN")` and is dropped unlogged.

        Read off the Java alone this looks like an error path; it is the normal one, and
        `macro-reference.tsv`'s `builtin:prop_set_is_nan` is what settled it.
        """
        if identifier == mc.PROPERTY:
            var = self.do_property()
        elif identifier == mc.TABLE:
            var = self.do_table()                                 # :316
        elif identifier == mc.ROI:
            from pyfiji.ij1 import macro_builtins_roi_color as roi_clr

            var = roi_clr.do_roi(self)                            # :317
        elif identifier == mc.ROI_MANAGER2:
            from pyfiji.ij1 import macro_builtins_roi_color as roi_clr

            var = roi_clr.do_roi_manager(self)                    # :318
        elif identifier == mc.IMAGE:
            from pyfiji.ij1 import macro_builtins_roi_color as roi_clr

            var = roi_clr.do_image(self)                          # :320
        elif identifier == mc.COLOR:
            from pyfiji.ij1 import macro_builtins_roi_color as roi_clr

            var = roi_clr.do_color(self)                          # :321
        else:
            self._refuse(identifier, "a Variable-returning built-in")
            var = None
        if var is None:                                           # :324-325
            var = Variable(0, float("nan"), None)
        return var

    def do_function(self, identifier: int) -> None:
        """`doFunction` — the `PREDEFINED_FUNCTION` band, five of the 104 built.

        These are the statements that act on ImageJ and answer nothing: `run`, `print`,
        `setThreshold`, `makeRectangle` and the rest. The five here are what
        `macros/InvertAllLuts.txt` calls; every other one is a row of its own to build and
        refuses under its own name.
        """
        if identifier == mc.REQUIRES:
            self.requires()
        elif identifier == mc.WAIT:
            from pyfiji.ij1 import macro_builtins_str_math as str_math

            str_math.do_wait(self)                                # :101
        elif identifier == mc.UPDATE_DISPLAY:
            # **`:124` is three statements and only the third is the method.** The
            # parentheses are eaten *here* — `updateDisplay()` itself parses nothing — and
            # `updateNeeded=true` is set *here* too, which inverts what the method's own
            # body seems to say: read alone, `update_display` looks like a no-op after a
            # `setLut` that has just cleared the flag, and from the language it is never
            # that, because this line sets it again. The flag's real job is to let **other**
            # built-ins (`finishUp`'s call at `Interpreter.java:2067`) skip a redraw.
            self.interp.get_parens()                              # :124
            self.updateNeeded = True                              # :124
            self.update_display()
        elif identifier == mc.GET_LUT:
            self.get_lut()
        elif identifier == mc.SET_LUT:
            self.set_lut()
        elif identifier == mc.GET_DIMENSIONS:
            self.get_dimensions()
        elif identifier == mc.RUN:
            self.do_run()                                         # :99
        elif identifier == mc.EXIT:
            self.exit()                                           # :137
        elif identifier == mc.GET_VOXEL_SIZE:
            self.get_voxel_size()                                 # :141
        elif identifier == mc.SET_RESULT:
            from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

            arr_tbl.set_result(self)                              # :148
        elif identifier == mc.UPDATE_RESULTS:
            from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

            arr_tbl.update_results(self)                          # :149
        elif identifier == mc.SAVE_SETTINGS:
            self.save_settings()                                  # :156
        elif identifier == mc.RESTORE_SETTINGS:
            self.restore_settings()                               # :157
        elif identifier == mc.SET_SLICE:
            self.set_slice()                                      # :163
        elif identifier == mc.SET_OPTION:
            self.set_option()                                     # :182
        elif identifier in (mc.PRINT, mc.WRITE):
            # `case PRINT: case WRITE: print(); break;` (`:105`) — **one arm and two
            # names.** `write` is the 1.x spelling and ij1 never separated them, so both
            # are in `BUILT_IDS` and neither has an arm of its own. No macro in `ij.jar`
            # calls `write`, which is why this costs nothing and is also why it could not
            # be left out without inventing a distinction.
            self.print_()                                         # :105
        elif identifier == mc.SHOW_STATUS:
            self.show_status()                                    # :128
        elif identifier == mc.SHOW_PROGRESS:
            self.show_progress()                                  # :129
        elif identifier == mc.SELECT_WINDOW:
            self.select_window()                                  # :101
        elif identifier == mc.SET_FOREGROUND_COLOR:
            self.set_foreground_color()                           # :110
        elif identifier == mc.SET_BACKGROUND_COLOR:
            self.set_background_color()                           # :111
        elif identifier == mc.SET_COLOR:
            self.set_color()                                      # :112
        elif identifier == mc.MAKE_RECTANGLE:
            self.make_rectangle()                                 # :116
        elif identifier == mc.DRAW_STRING:
            self.draw_string()                                    # :125
        elif identifier == mc.SET_BATCH_MODE:
            self.set_batch_mode()                                 # :150
        elif identifier == mc.SET_JUSTIFICATION:
            self.set_justification()                              # :151
        elif identifier == mc.SET_FONT:
            self.set_font()                                       # :160
        elif identifier == mc.NEW_IMAGE:
            self.new_image()                                      # :164
        elif identifier == mc.RENAME:
            # **The only one of the twelve with no method behind it**: `:168` is
            # `case RENAME: getImage().setTitle(getStringArg()); break;`, the whole
            # built-in on the `case` label. Kept inline for that reason — a
            # `def rename` here would be a method ij1 does not have, and the next
            # reader comparing the two files would go looking for it.
            self.get_image().set_title(self.get_string_arg())     # :168
        elif identifier == mc.RESET_MIN_MAX:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.reset_min_and_max(self)                        # :103
        elif identifier == mc.SET_MIN_MAX:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_min_and_max(self)                          # :107
        elif identifier == mc.SET_THRESHOLD:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_threshold(self)                            # :108
        elif identifier == mc.MAKE_LINE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.make_line(self)                                # :113
        elif identifier == mc.MAKE_OVAL:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.make_oval(self)                                # :115
        elif identifier in (mc.SET_PIXEL, mc.PUT_PIXEL):
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_pixel(self)                                # :132
        elif identifier == mc.SELECT_IMAGE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.select_image(self)                             # :136
        elif identifier == mc.GET_THRESHOLD:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_threshold(self)                            # :153
        elif identifier == mc.GET_PIXEL_SIZE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_pixel_size(self)                           # :154
        elif identifier == mc.OPEN:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.open_(self)                                    # :159
        elif identifier == mc.CLOSE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.close_(self)                                   # :162
        elif identifier == mc.SAVE_AS:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.save_as(self)                                  # :166
        elif identifier == mc.SET_AUTO_THRESHOLD:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_auto_threshold(self)                       # :167
        elif identifier == mc.GET_STATISTICS:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_statistics(self, True)                     # :169
        elif identifier == mc.GET_RAW_STATISTICS:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_statistics(self, False)                    # :170
        elif identifier == mc.MAKE_POLYGON:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.make_polygon(self)                             # :179
        elif identifier == _RESET_THRESHOLD:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.reset_threshold(self)                          # :104
        elif identifier == _INVERT:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.invert_(self)
        elif identifier == _DO_WAND:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.do_wand(self)                                  # :106
        elif identifier == _SET_TOOL:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_tool(self)                                 # :109
        elif identifier in (_MOVE_TO, _LINE_TO, _DRAW_LINE):
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            if identifier == _MOVE_TO:
                img_io.move_to(self)                              # :120
            elif identifier == _LINE_TO:
                img_io.line_to(self)                              # :119
            else:
                img_io.draw_line(self)                            # :121
        elif identifier in (_SNAPSHOT, _RESET, _FILL):
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.do_ip_method(self, identifier)                 # :133
        elif identifier == mc.SET_LINE_WIDTH:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_line_width(self)                           # :134
        elif identifier == _CHANGE_VALUES:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.change_values(self)                            # :135
        elif identifier == _GET_HISTOGRAM:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_histogram(self)                            # :142
        elif identifier in (_GET_BOUNDING_RECT, _GET_BOUNDS):
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_bounds(self, True)                         # :143
        elif identifier == _GET_COORDINATES:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_selection_coordinates(self)                # :146
        elif identifier == _SETUP_UNDO:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.setup_undo(self)                               # :155
        elif identifier == _GET_MIN_AND_MAX:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.get_min_and_max(self)                          # :161
        elif identifier == _SAVE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.save_(self)                                    # :165
        elif identifier == _SET_VOXEL_SIZE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_voxel_size(self)                           # :173
        elif identifier == _GET_DATE_AND_TIME:
            from pyfiji.ij1 import macro_builtins_str_math as str_math

            str_math.get_date_and_time(self)                      # :175
        elif identifier == _SET_METADATA:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_metadata(self)                             # :176
        elif identifier == _CALCULATOR:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.image_calculator(self)                         # :177
        elif identifier == _SET_RGB_WEIGHTS:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_rgb_weights(self)                          # :178
        elif identifier == _SET_SELECTION_NAME:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_selection_name(self)                       # :180
        elif identifier in (_DRAW_RECT, _FILL_RECT, _DRAW_OVAL, _FILL_OVAL):
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.draw_or_fill(self, identifier)                 # :181
        elif identifier == _SET_SELECTION_LOC:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_selection_location(self)                   # :184
        elif identifier == _TO_SCALED:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.to_scaled(self)                                # :191
        elif identifier == _TO_UNSCALED:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.to_unscaled(self)                              # :192
        elif identifier == _BEEP:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.beep(self)                                     # :102
        elif identifier == _AUTO_UPDATE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.auto_update(self)                              # :123
        elif identifier == _SET_PASTE_MODE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.set_paste_mode(self)                           # :126
        elif identifier == _DO_COMMAND:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.do_command(self)                               # :127
        elif identifier == _MAKE_SELECTION:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.make_selection(self)                           # :147
        elif identifier == _FLOOD_FILL:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.flood_fill(self)                               # :171
        elif identifier == _MAKE_POINT:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.make_point(self)                               # :187
        elif identifier == _MAKE_ELLIPSE:
            from pyfiji.ij1 import macro_builtins_image_io as img_io

            img_io.make_ellipse(self)                             # :189
        elif identifier in (_MAKE_TEXT, _MAKE_ARROW, _MAKE_ROTATED_RECTANGLE,
                            _SET_Z_COORDINATE, _SET_LOCATION, _GET_LOCATION_AND_SIZE,
                            _SHOW_MESSAGE, _SHOW_MESSAGE_WITH_CANCEL, _SHOW_TEXT,
                            _WAIT_FOR_USER, _RESTORE_PREVIOUS_TOOL, _SET_KEY_DOWN,
                            _GET_LINE, _GET_CURSOR_LOC, _GET_DISPLAYED_AREA):
            from pyfiji.ij1 import macro_builtins_ui_misc as ui_misc

            if identifier == _MAKE_TEXT:
                ui_misc.make_text(self)                           # :188
            elif identifier == _MAKE_ARROW:
                ui_misc.make_arrow(self)                          # :114
            elif identifier == _MAKE_ROTATED_RECTANGLE:
                ui_misc.make_rotated_rectangle(self)              # :117
            elif identifier == _SET_Z_COORDINATE:
                ui_misc.set_z_coordinate(self)                    # :152
            elif identifier == _SET_LOCATION:
                ui_misc.set_location(self)                        # :138
            elif identifier == _GET_LOCATION_AND_SIZE:
                ui_misc.get_location_and_size(self)               # :174
            elif identifier == _SHOW_MESSAGE:
                ui_misc.show_message(self, False)                 # :130
            elif identifier == _SHOW_MESSAGE_WITH_CANCEL:
                ui_misc.show_message(self, True)                  # :131
            elif identifier == _SHOW_TEXT:
                ui_misc.show_text(self)                           # :183
            elif identifier == _WAIT_FOR_USER:
                ui_misc.wait_for_user(self)                       # :186
            elif identifier == _RESTORE_PREVIOUS_TOOL:
                ui_misc.restore_previous_tool(self)               # :172
            elif identifier == _SET_KEY_DOWN:
                ui_misc.set_key_down(self)                        # :158
            elif identifier == _GET_LINE:
                ui_misc.get_line(self)                            # :140
            elif identifier == _GET_CURSOR_LOC:
                ui_misc.get_cursor_loc(self)                      # :139
            else:
                ui_misc.get_displayed_area(self)                  # :190
        elif identifier == _DUMP:
            self.dump()                                           # :118
        else:
            self._refuse(identifier, "a built-in statement")

    def _refuse(self, identifier: int, kind: str):
        """Name the built-in a macro reached, by the spelling the macro used.

        `macro_constants.FUNCTION_NAMES` is derived from the five name tables, so this
        message cannot drift from the symbol table: a built-in that exists in the language
        is in that dict, and one that is not is a number this port invented.
        """
        name = mc.FUNCTION_NAMES.get(identifier, f"id {identifier}")
        raise NotTranscribed(
            f"the macro language's `{name}()` ({kind}, ij.macro.Functions) is not "
            f"transcribed. [#578](https://github.com/aseeber/PyFiji/issues/578) built the "
            f"interpreter core and the sixteen math built-ins and "
            f"[#586](https://github.com/aseeber/PyFiji/issues/586) the eight "
            f"macros/InvertAllLuts.txt calls; see functions.py's docstring for what the "
            f"two slices are")

    # -- the built-ins this slice has ----------------------------------------------------

    def math(self, identifier: int) -> float:
        """`:407-424` — one argument, twelve functions.

        `java.lang.Math` and CPython's `math` are the same libm on this platform for the
        transcendentals, and they differ in what they **raise**: `math.log(0)`,
        `math.sqrt(-1)`, `math.asin(2)` and `math.exp(1000)` all raise where Java answers
        -Infinity, NaN, NaN and Infinity. The reference drives all four.
        """
        arg = self.get_arg()
        if identifier == mc.ABS:
            return abs(arg)
        if identifier == mc.COS:
            return math.cos(arg)
        if identifier == mc.EXP:
            try:
                return math.exp(arg)
            except OverflowError:
                return math.inf
        if identifier == mc.FLOOR:
            return _jfloor(arg)
        if identifier == mc.LOG:
            if math.isnan(arg) or arg < 0.0:
                return float("nan")
            if arg == 0.0:
                return -math.inf
            return math.log(arg)
        if identifier == mc.ROUND:
            return _jfloor(arg + 0.5)                             # :415
        if identifier == mc.SIN:
            return math.sin(arg)
        if identifier == mc.SQRT:
            if math.isnan(arg) or arg < 0.0:
                return float("nan")
            return math.sqrt(arg)
        if identifier == mc.TAN:
            return math.tan(arg)
        if identifier == mc.ATAN:
            return math.atan(arg)
        if identifier == mc.ASIN:
            return math.asin(arg) if -1.0 <= arg <= 1.0 else float("nan")
        if identifier == mc.ACOS:
            return math.acos(arg) if -1.0 <= arg <= 1.0 else float("nan")
        return 0.0

    def math2(self, identifier: int) -> float:
        """`:426-436` — two arguments, four functions.

        **`Math.min`/`Math.max` propagate NaN and Python's `min`/`max` do not**: Java's
        answer for `minOf(NaN,1)` is NaN, and `min(float("nan"), 1)` is `nan` only because
        of argument order — `min(1, float("nan"))` is `1`. Spelled explicitly for that.
        `Math.pow(-8, 1/3)` is NaN in both.
        """
        a1 = self.get_first_arg()
        a2 = self.get_last_arg()
        if identifier == mc.MIN_OF:
            if math.isnan(a1) or math.isnan(a2):
                return float("nan")
            return min(a1, a2)
        if identifier == mc.MAX_OF:
            if math.isnan(a1) or math.isnan(a2):
                return float("nan")
            return max(a1, a2)
        if identifier == mc.POW:
            return _jpow(a1, a2)
        if identifier == mc.ATAN2:
            return math.atan2(a1, a2)
        return 0.0

    def get_pixel(self) -> float:
        """`:968-1004` — two-arg (`(x, y)`, integral or interpolated) and one-arg (`(index)`).

        Two-argument integral coordinates read `ip.getPixel(x,y)` (or `getPixelValue` for
        a float image); fractional coordinates call `ColorProcessor.getPixelInterpolated`
        for RGB or `ImageProcessor.getInterpolatedValue` on an uncalibrated plane; the
        one-argument form reads `ColorProcessor.get(index)` or `ip.getf(index)`.
        """
        self.interp.get_left_paren()                              # :969
        a1 = self.interp.get_expression()                         # :970
        plane = self._get_plane()                                 # :971
        value = 0.0                                               # :972
        self.interp.get_token()                                   # :973
        if self.interp.token == ord(','):                          # :974
            a2 = self.interp.get_expression()                     # :975
            self.interp.get_right_paren()                         # :976
            ia1 = java_math.cast_int(a1)                          # :977
            ia2 = java_math.cast_int(a2)                          # :978
            if a1 == ia1 and a2 == ia2:                           # :979
                value = self._pixel_at(plane, ia1, ia2)           # :980-983
            else:
                from dataclasses import replace

                from pyfiji.ij1 import image_plus, image_processor

                if plane.image_type == image_plus.COLOR_RGB:      # :985
                    res = image_processor.get_pixel_interpolated(
                        plane, a1, a2, image_processor.BILINEAR, 0.0)
                    value = float(java_math.int32(int(res.item())))   # :986
                else:                                             # :987-994
                    uncal = (replace(plane, c_table=None)
                             if plane.c_table is not None else plane)
                    value = float(image_processor.get_interpolated_value(
                        uncal, a1, a2).item())                    # :992
        else:
            if self.interp.token != ord(')'):                      # :997
                self.interp.error("')' expected")
            from pyfiji.ij1 import image_plus

            idx = java_math.cast_int(a1)
            pixels = plane.pixels
            height, width = pixels.shape[0], pixels.shape[1]
            if idx < 0 or idx >= width * height:
                raise IndexError(
                    f"Index {idx} out of bounds for length {width * height}")
            y, x = divmod(idx, width)
            if plane.image_type == image_plus.COLOR_RGB:          # :998
                value = float(java_math.int32(int(pixels[y, x]))) # :999
            else:                                                 # :1000
                value = (float(pixels[y, x])
                         if plane.image_type == image_plus.GRAY32
                         else float(int(pixels[y, x])))           # :1001
        return value                                              # :1003

    @staticmethod
    def _pixel_at(plane, x: int, y: int) -> float:
        """`ip.getPixel(x,y)` for an integer image and `ip.getPixelValue(x,y)` for a float
        one, which is `:980-983`'s `instanceof FloatProcessor` fork.

        Out of bounds answers 0 in both, which is `ImageProcessor.getPixel`'s own contract
        and not a guard added here.

        **AN RGB PIXEL IS A NEGATIVE NUMBER AND THIS ANSWERED A POSITIVE ONE.**
        `ColorProcessor.getPixel(int,int)` (`ColorProcessor.java:295-300`) returns the
        packed `int` **with its alpha byte**, and `:983` widens that `int` to a `double`,
        so a white pixel is `0xFFFFFFFF` as a signed Java int — **-1** — where the plane
        here is `uint32` and `int(pixels[y, x])` is 4294967295. Every opaque RGB pixel was
        wrong by 2^32 and nothing could tell: `getPixel` is the only built-in that reads
        one, and until [#612](https://github.com/aseeber/PyFiji/issues/612) built
        `newImage` the macro language had no way to put an RGB image in front of it.
        #598's rule with the unit changed again — a statement no built-in can reach is a
        statement no cell can check.

        The 8- and 16-bit arms are unaffected: their planes are `uint8`/`uint16`, ij1's
        `ByteProcessor`/`ShortProcessor` mask to `0xff`/`0xffff`, and both sides are
        already unsigned.
        """
        from pyfiji.ij1 import image_plus

        pixels = plane.pixels
        height, width = pixels.shape[0], pixels.shape[1]
        if x < 0 or y < 0 or x >= width or y >= height:
            return 0.0
        if plane.image_type == image_plus.GRAY32:
            return float(pixels[y, x])
        if plane.image_type == image_plus.COLOR_RGB:
            return float(java_math.int32(int(pixels[y, x])))             # :983
        return float(int(pixels[y, x]))

    def get_image(self):
        """`getImage()`, `:909-916` — `IJ.getImage(interp)` plus a window guard.

        The guard is named absent in the module docstring. The lookup itself is ij1's:
        a temp current image first, then the real one, and an error if there is neither.
        """
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.temp_current_image
        if imp is None:
            imp = WindowManager.current_image
        if imp is None:
            self.interp.error("There are no images open")
        self._default_ip = None                                   # :913
        return imp

    def _get_plane(self):
        """`getProcessor()`, `:924-937`, reduced to the plane.

        `:925`'s `defaultIP==null` cache and `:927-934`'s latch are the parts a `Plane`
        cannot hold: ADR 0007's processor is frozen and carries no drawing state, so the
        colour the latch would have written is computed per call by `_drawing_color`
        below and the line width is `globalLineWidth`, which nothing writes.
        """
        if self._default_ip is not None:                          # :925
            imp, n = self._default_ip
            c, z, t = imp.position_from_index(n)
            return imp.processor(c, z, t)
        return self.get_image().processor()

    def _drawing_color(self, plane=None):
        """`getProcessor:929-934`'s three-way chain, as a value instead of a latch.

            if (globalColor!=null) defaultIP.setColor(globalColor);
            else if (!Double.isNaN(globalValue)) defaultIP.setValue(globalValue);
            else defaultIP.setColor(Toolbar.getForegroundColor());

        **The order is the method.** A macro that has called `setColor("red")` draws red;
        one that has called `setColor(128)` on an 8-bit image draws with a *value* and
        not a colour, which is a different thing on a LUT image; one that has called
        neither draws in the toolbar's foreground, which is a preference. `setColor`'s
        numeric-triple arm writes `globalColor` **and** NaNs `globalValue` (`:786-787`),
        so the first two can never both be set.

        Returns an `(r, g, b)` triple, which is what `image_processor.draw_string` takes.
        For `globalValue` on an 8-bit grayscale (no custom LUT) or 24-bit RGB plane, maps
        directly to the equivalent `(r, g, b)` triple; on 16-/32-bit or LUT-indexed planes,
        `_drawing_raw_value` supplies `globalValue` directly to `fill_value`.
        """
        from pyfiji.ij1 import image_processor, toolbar

        if self.globalColor is not None:                          # :929-930
            return self.globalColor
        if not math.isnan(self.globalValue):                      # :931
            if plane is not None and plane.image_type == image_processor.GRAY8:
                v = min(max(_jint(self.globalValue), 0), 255)
                rgb = ((v, v, v) if plane.palette is None
                       else tuple(int(c) for c in plane.palette[v]))
                if image_processor.best_index(plane, rgb) == v:
                    return rgb
            if plane is not None and plane.image_type == image_processor.COLOR_RGB:
                v = _jint(self.globalValue)
                return ((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF)
            return (0, 0, 0)
        return toolbar.get_foreground_color()                     # :934

    def _drawing_raw_value(self, plane=None) -> float | None:
        """Raw `setValue` pixel value when `globalValue` cannot be expressed as `(r, g, b)`."""
        from pyfiji.ij1 import image_processor

        if self.globalColor is not None or math.isnan(self.globalValue):
            return None
        if plane is not None and plane.image_type == image_processor.GRAY8:
            v = min(max(_jint(self.globalValue), 0), 255)
            rgb = ((v, v, v) if plane.palette is None
                   else tuple(int(c) for c in plane.palette[v]))
            if image_processor.best_index(plane, rgb) == v:
                return None
        if plane is not None and plane.image_type == image_processor.COLOR_RGB:
            return None
        return float(self.globalValue)

    def update_and_draw(self) -> None:
        """`updateAndDraw()`, `:1076-1085` — **not `ImagePlus.updateAndDraw`.**

            if (autoUpdate) {
                ImagePlus imp = defaultImp;
                if (imp==null) imp = getImage();
                imp.updateChannelAndDraw();
                imp.changes = true;
            } else
                updateNeeded = true;

        Two names one character apart and the other one is `update_display` below, which
        is the built-in. This is the private helper every *drawing* built-in ends in, and
        the difference that matters is `:1082`: it sets `changes`, so a macro that draws
        marks the image modified where `updateDisplay()` does not.

        `defaultImp` is the `getImage` cache this port does not keep (module docstring),
        so `:1078-1080` collapses to the `getImage()` it falls through to.
        """
        if self.autoUpdate:                                       # :1077
            imp = self.get_image()                                # :1078-1080
            # `:1081`'s `updateChannelAndDraw()` is `ImagePlus.java:386-388`, whose whole
            # body is `updateAndDraw()`. `CompositeImage` overrides it to redraw one
            # channel; no image this port makes is a `CompositeImage` through that class,
            # so the base method is the one that runs and it is named here.
            imp.update_and_draw()                                 # :1081
            imp.changes = True                                    # :1082
        else:
            self.updateNeeded = True                              # :1084

    def reset_image(self) -> None:
        """`resetImage()`, `:918-922` — `defaultImp = defaultIP = null; fontSet = false`.

        `defaultImp` is not cached here; `self._default_ip` (written by `setZCoordinate`)
        and `self.fontSet` are both cleared so the next built-in re-reads the current
        slice and re-applies the macro's font.
        """
        self._default_ip = None                                   # :920
        self.fontSet = False                                      # :921

    def get_color(self):
        """`getColor()`, `:651-685` — **this class's own thirteen-name table, not
        `Colors.getColor`.**

            String color = getString().toLowerCase(Locale.US);
            if (color.equals("black")) return Color.black;
            ... twelve more ...
            else if (color.startsWith("#")) return Colors.decode(color, Color.black);
            else interp.error("'red', 'green', or '#0000ff' etc. expected");

        **`ij.plugin.Colors` has a *different* table and this one does not use it.**
        `Colors.getColor` (`Colors.java:109-137`) knows eleven names and `orange` is in
        both; this one knows thirteen, including `darkgray`, `lightgray` and `pink`,
        which `Colors.getColor` does not. So `setColor("pink")` works and
        `Overlay`'s `setStrokeColor("pink")` does not, and a port that routed both
        through one parser would have made the second work too.

        The thirteen values are `java.awt.Color`'s own constants, which are not all the
        obvious ones: `orange` is `(255,200,0)` and not `(255,165,0)`, `pink` is
        `(255,175,175)`, and the three greys are 64, 128 and 192.

        NOT TRANSCRIBED: `:680-681`'s `#rrggbb` arm, which is `Colors.decode` —
        `ij1/colors.py` says what that is and what else wants it.
        """
        from pyfiji.ij1 import colors
        from pyfiji.ij1.interpreter import _to_lower_us

        color = _to_lower_us(self.get_string())                   # :652-653
        named = _AWT_COLORS.get(color)                            # :654-679
        if named is not None:
            return named
        if color.startswith("#"):                                 # :680
            return colors.decode(color, (0, 0, 0))                # :681
        self.interp.error(                                        # :683
            "'red', 'green', or '#0000ff' etc. expected")
        return None                                               # :684

    # -- the eleven drawing built-ins, #612 ----------------------------------------------

    def get_list(self):
        """`getList()`, `:4916-4955` — five keys, and only one of them is about images.

            String key = getStringArg().toLowerCase();
            if (key.equals("java.properties")) ... System.getProperties() ...
            else if (key.equals("image.titles")) ... WindowManager.getImageTitles() ...
            else if (key.equals("window.titles")) ... getNonImageTitles() ...
            else if (key.equals("threshold.methods")) ... AutoThresholder.getMethods() ...
            else if (key.equals("luts")) ... IJ.getLuts() ...
            else interp.error("Unvalid key");

        **The key is lower-cased and the macro spells it `"LUTs"`**, so the comparison at
        `:4945` is against `"luts"` and a reader matching the macro's spelling would
        never enter the arm. `"Unvalid key"` at `:4952` is ij1's spelling and is kept.

        ~~`java.properties` is `the JVM's own property table`, which is one of
        `command_survey`'s own mechanism names (`Plugins ▸ Utilities ▸ ImageJ
        Properties...`), so that arm refuses under the name the queue already uses rather
        than inventing a second one for the same absence.~~

        **`java.properties` runs as of [#648](https://github.com/aseeber/PyFiji/issues/648)**,
        and the paragraph above had gone false in two places on the commit that ran
        `ImageJ Properties`: that row no longer waits on anything, and the mechanism name it
        cited left `command_survey.MECHANISM_NAMES` with it. #646's **R1** is what decides
        the arm — this process's runtime properties, under the names
        `ij1/system_properties.py` classifies — and `JavaProperties.doFullDump` is the same
        ruling one door over, which is why the two were filed under one name while both
        refused.

        **`:4919-4926` returns the table's KEYS and not its entries**, which the five-line
        sketch above hides: `en.nextElement()` is a key, so a macro gets
        `["os.name", "user.home", ...]` and has to call `getInfo` per name for a value.
        `doFullDump` is the one that prints both, which is why the two look alike and are
        not — and it is why the counterpart here is `properties()`'s keys rather than
        `property_names()`: ij1 enumerates the **live** table, a `Hashtable` cannot hold a
        null, and `properties()` drops exactly the names whose thunk answered `None`.

        The order diverges and nothing can depend on it: `props.keys()` is a `Hashtable`
        enumeration, so ij1's array is in no order at all and two runs of one JVM can
        disagree. PyFiji's is `java_properties.PROPERTY_KEYS`' — `run`'s own `show` order —
        which `system_properties.properties` argues at the line.
        """
        from pyfiji.ij1 import system_properties
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import _to_lower_us
        from pyfiji.ij1.window_manager import WindowManager

        key = _to_lower_us(self.get_string_arg())                 # :4917
        if key == "java.properties":                              # :4918
            return [Variable(0, 0.0, name)                        # :4921-4924
                    for name in system_properties.properties()]   # :4919-4920
        if key == "image.titles":                                 # :4927
            return [Variable(0, 0.0, t)                           # :4929-4932
                    for t in WindowManager.get_image_titles()]
        if key == "window.titles":                                # :4933
            return [Variable(0, 0.0, t)                           # :4935-4938
                    for t in WindowManager.get_non_image_titles()]
        if key == "threshold.methods":                            # :4939
            from pyfiji.ij1 import auto_thresholder

            return [Variable(0, 0.0, name)                        # :4941-4944
                    for name in auto_thresholder.get_methods()]   # :4940
        if key == "luts":                                         # :4945
            return [Variable(0, 0.0, name)                        # :4947-4950
                    for name in IJ.get_luts()]                    # :4946
        self.interp.error("Unvalid key")                          # :4952
        return None                                               # :4953

    def select_window(self) -> None:
        """`selectWindow()`, `:709-718`.

            String title = getStringArg();
            if (resultsPending && "Results".equals(title)) {
                ResultsTable rt = ResultsTable.getResultsTable();
                if (rt!=null && rt.size()>0) rt.show("Results");
            }
            IJ.selectWindow(title);
            resetImage();

        **`"Results".equals(title)` and not the other way round**, so a null title is
        false rather than a throw — which cannot happen here, because `getStringArg`
        never returns null.

        `resultsPending` is `setResult`'s flag, named absent in the module docstring with
        the rest of `finishUp`'s teardown, and `setResult` is not built — so the arm is
        unreachable and is spelled as the field test it is.
        """
        from pyfiji.ij1.ij import IJ

        title = self.get_string_arg()                             # :710
        # `:711-715`'s `resultsPending` arm — see the docstring.
        IJ.select_window_by_title(title)                          # :716
        self.reset_image()                                        # :717

    def set_foreground_color(self) -> None:
        """`setForegroundColor()`, `:720-743`.

            boolean isImage = WindowManager.getCurrentImage()!=null;
            int lnWidth = 0;
            if (isImage) lnWidth = getProcessor().getLineWidth();
            int arg1 = (int)getFirstArg();
            if (interp.nextToken()==')') { getRightParen();
                red=(arg1&0xff0000)>>16; green=(arg1&0xff00)>>8; blue=arg1&0xff; }
            else { red=arg1; green=(int)getNextArg(); blue=(int)getLastArg(); }
            IJ.setForegroundColor(red, green, blue);
            resetImage();
            if (isImage) setLineWidth(lnWidth);
            globalColor = null;
            globalValue = Double.NaN;

        **ONE ARGUMENT IS A PACKED INT AND THREE ARE CHANNELS**, decided by looking at
        the token after the first expression (`:727`). So `setForegroundColor(0xff0000)`
        is red and `setForegroundColor(255)` is **blue** — `255 & 0xff` — which is the
        trap the three-argument form exists to avoid. No clamping here; `Colors.toColor`
        does it one call down.

        **The line width is read before and written after** (`:722-724`, `:740`) for a
        reason the method does not say: `IJ.setForegroundColor` ends in
        `ip.setColor(c)`, and `ImageProcessor.setColor` **resets the line width to 1**
        (`ImageProcessor.java:417`), so without this round trip a macro that set a pen
        width and then changed colour would silently get a one-pixel pen. `globalLineWidth`
        is preserved across the call here just as in ij1.

        **The last two statements undo the colour this method just set** (`:741-742`), so
        `setForegroundColor` changes what the *toolbar* holds and clears what the *macro*
        had armed; the next `drawString` falls through `_drawing_color`'s chain to the
        toolbar and therefore does draw in the new colour, by a different route.
        """
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.current_image                         # :721
        is_image = imp is not None                                # :721
        ln_width = 0                                              # :722
        if is_image:                                              # :723
            ln_width = self.globalLineWidth                       # :724, getLineWidth
        red, green, blue = self._color_args()                     # :725-736
        IJ.set_foreground_color(red, green, blue)                 # :737
        if imp is not None:                                       # Toolbar.java:954
            self._image_fill_state.pop(imp.id, None)
        self.reset_image()                                        # :738
        if is_image:                                              # :739
            self.globalLineWidth = ln_width                       # :740, setLineWidth
        self.globalColor = None                                   # :741
        self.globalValue = float("nan")                           # :742

    def set_background_color(self) -> None:
        """`setBackgroundColor()`, `:745-760` — the same argument grammar and **none** of
        the four statements around it.

            int arg1 = (int)getFirstArg(); ... same packed-or-triple fork ...
            IJ.setBackgroundColor(red, green, blue);
            resetImage();

        No line-width round trip, because `IJ.setBackgroundColor` does not touch a
        processor; and no `globalColor = null`, because the background colour is not the
        one a macro draws with. The asymmetry is the whole difference between the two
        built-ins and it is three statements wide.
        """
        from pyfiji.ij1.ij import IJ

        red, green, blue = self._color_args()                     # :746-757
        IJ.set_background_color(red, green, blue)                 # :758
        self.reset_image()                                        # :759

    def _color_args(self):
        """`:726-736` and `:747-757`, the identical fork the two colour setters share.

            int arg1 = (int)getFirstArg();
            if (interp.nextToken()==')') { interp.getRightParen();
                red = (arg1&0xff0000)>>16; green = (arg1&0xff00)>>8; blue = arg1&0xff; }
            else { red = arg1; green = (int)getNextArg(); blue = (int)getLastArg(); }

        Twelve lines written out twice in ij1, character for character. Named here rather
        than repeated, which is this repo's rule for an expression ij1 duplicates; both
        call sites cite their own range.

        `(int)` on a double is Java's truncation toward zero, which `_jint` is.
        """
        arg1 = _jint(self.get_first_arg())                        # :726
        if self.interp.next_token() == ord(')'):                  # :727
            self.interp.get_right_paren()                         # :728
            return ((arg1 & 0xFF0000) >> 16,                      # :729
                    (arg1 & 0xFF00) >> 8,                         # :730
                    arg1 & 0xFF)                                  # :731
        return (arg1,                                             # :733
                _jint(self.get_next_arg()),                       # :734
                _jint(self.get_last_arg()))                       # :735

    def set_color(self) -> None:
        """`setColor()`, `:762-792` — all three argument shapes (string, 1-arg numeric, 3-arg RGB).

            interp.getLeftParen();
            if (isStringArg()) { globalColor = getColor(); globalValue = Double.NaN;
                ... getProcessor().setColor(globalColor); fillColorSet(true); ...
                interp.getRightParen(); return; }
            double arg1 = interp.getExpression();
            if (interp.nextToken()==')') { interp.getRightParen(); setColor(arg1); return; }
            int red=(int)arg1, green=(int)getNextArg(), blue=(int)getLastArg();
            if (red<0) red=0; ... if (blue>255) blue=255;
            globalColor = new Color(red, green, blue);
            globalValue = Double.NaN;
            if (WindowManager.getCurrentImage()!=null) { ... setColor(globalColor); ... }

        **The clamp here is `Colors.toColor`'s, written out again** (`:784-785`) — the
        third spelling of one rule in this tree, after `Colors.java:242-243` and the
        reading of it in `ij1/colors.py`. ij1 does not call its own helper on this path.

        The one-argument numeric arm (`:778-782`) dispatches to `set_color_value`
        (`Functions.setColor(double)`, `Functions.java:794-817`), which range-checks
        8-bit/16-bit (including signed-16-bit `+32768` offset), stores `globalValue`,
        clears `globalColor`, and latches per-image `fillColorSet(true)` for `run("Fill")`.

        `overlayPath`'s `addDrawingToOverlay` (`:769-770`) is the overlay-recording mode
        `Overlay.drawLine` and friends switch on; nothing in this port sets it and
        `setLineWidth` names the same field.
        """
        from pyfiji.ij1.window_manager import WindowManager

        self.interp.get_left_paren()                              # :763
        if self.is_string_arg():                                  # :764
            self.globalColor = self.get_color()                   # :765
            self.globalValue = float("nan")                       # :766
            imp = WindowManager.current_image                     # :767
            if imp is not None:                                   # :768
                self._image_fill_state[imp.id] = ("color", self.globalColor)  # :771-772
            self.interp.get_right_paren()                         # :774
            return                                                # :775
        arg1 = self.interp.get_expression()                       # :777
        if self.interp.next_token() == ord(')'):                  # :778
            self.interp.get_right_paren()                         # :779
            self.set_color_value(arg1)                            # :780
            return                                                # :781
        red, green, blue = (_jint(arg1), _jint(self.get_next_arg()),   # :783
                            _jint(self.get_last_arg()))
        red = 0 if red < 0 else (255 if red > 255 else red)       # :784-785
        green = 0 if green < 0 else (255 if green > 255 else green)
        blue = 0 if blue < 0 else (255 if blue > 255 else blue)
        self.globalColor = (red, green, blue)                     # :786
        self.globalValue = float("nan")                           # :787
        imp = WindowManager.current_image                         # :788
        if imp is not None:                                       # :788
            self._image_fill_state[imp.id] = ("color", self.globalColor)  # :789-790

    def set_color_value(self, value: float) -> None:
        """`setColor(double)`, `Functions.java:794-817`.

            ImageProcessor ip = getProcessor();
            ImagePlus imp = getImage();
            switch (imp.getBitDepth()) {
                case 8:
                    if (value<0 || value>255)
                        interp.error("Argument out of 8-bit range (0-255)");
                    ip.setValue(value); break;
                case 16:
                    if (imp.getLocalCalibration().isSigned16Bit()) value += 32768;
                    if (value<0 || value>65535)
                        interp.error("Argument out of 16-bit range (0-65535)");
                    ip.setValue(value); break;
                default:
                    ip.setValue(value); break;
            }
            globalValue = value;
            globalColor = null;
            ip.fillColorSet(true);
        """
        imp = self.get_image()                                    # :795-796
        bit_depth = imp.bit_depth()                               # :797
        if bit_depth == 8:                                        # :798
            if value < 0 or value > 255:                          # :799
                self.interp.error("Argument out of 8-bit range (0-255)")  # :800
        elif bit_depth == 16:                                     # :803
            if imp.calibration.is_signed_16bit():                 # :804
                value += 32768                                    # :805
            if value < 0 or value > 65535:                        # :806
                self.interp.error("Argument out of 16-bit range (0-65535)")  # :807
        self.globalValue = float(value)                           # :814
        self.globalColor = None                                   # :815
        self._image_fill_state[imp.id] = ("value", self.globalValue)  # :801/:808/:811, :816

    def make_rectangle(self) -> None:
        """`makeRectangle()`, `:877-902`.

            Roi previousRoi = getImage().getRoi();
            if (shiftKeyDown||altKeyDown) getImage().saveRoi();
            double x = getFirstArg(); ... h = getNextArg();
            int arcSize = 0;
            if (interp.nextToken()==',') { interp.getComma();
                arcSize = (int)interp.getExpression(); }
            interp.getRightParen();
            if (arcSize<1) IJ.makeRectangle(x, y, w, h);
            else { getImage().setRoi(new Roi(x,y,w,h,arcSize)); }
            Roi roi = getImage().getRoi();
            if (previousRoi!=null && roi!=null) updateRoi(roi);
            resetImage();
            shiftKeyDown = altKeyDown = false;
            IJ.setKeyUp(IJ.ALL_KEYS);

        **The four coordinates are read as doubles and handed to the `int` overload**
        (`:891`), so Java narrows each one at the call — truncation toward zero, not
        rounding. `makeRectangle(1.9, 1.9, 2.9, 2.9)` is `(1,1,2,2)`.

        **`previousRoi` is read before the arguments are parsed** (`:878`), which matters
        because `getImage()` can error: a macro with no image open fails on the ROI read
        rather than on the first argument.

        NOT TRANSCRIBED, and neither is reachable from a macro this port runs:
        `:879`'s shift/alt `saveRoi`, since `Functions.shiftKeyDown` is set by
        `IJ.setKeyDown` and nothing here presses a key; and `:896-898`'s `updateRoi`,
        which repaints a canvas. `:901`'s `IJ.setKeyUp(ALL_KEYS)` is the same absence as
        `:879`. `:892-895`'s rounded-rectangle arm delegates to `roi.of_doubles`.
        """
        from pyfiji.ij1.ij import IJ

        # `:878`'s `previousRoi` read and `:879`'s shift/alt arm — see the docstring.
        self.get_image()                                          # :878
        x = self.get_first_arg()                                  # :880
        y = self.get_next_arg()                                   # :881
        w = self.get_next_arg()                                   # :882
        h = self.get_next_arg()                                   # :883
        arc_size = 0                                              # :884
        if self.interp.next_token() == ord(','):                  # :885
            self.interp.get_comma()                               # :886
            arc_size = _jint(self.interp.get_expression())        # :887
        self.interp.get_right_paren()                             # :889
        if arc_size < 1:                                          # :890
            IJ.make_rectangle(_jint(x), _jint(y), _jint(w), _jint(h))   # :891
        else:
            from pyfiji.ij1 import roi as roi_module

            imp = self.get_image()                                # :893
            imp.set_roi(roi_module.of_doubles(                    # :894
                x, y, w, h, corner_diameter=arc_size))
        # `:896-898`'s `updateRoi` — see the docstring.
        self.reset_image()                                        # :899

    def set_justification(self) -> None:
        """`setJustification()`, `:1125-1133`.

            String str = getStringArg().toLowerCase(Locale.US);
            int just = ImageProcessor.LEFT_JUSTIFY;
            if (str.equals("center")) just = ImageProcessor.CENTER_JUSTIFY;
            else if (str.equals("right")) just = ImageProcessor.RIGHT_JUSTIFY;
            justification = just;

        **An unrecognised word is left-justified and not an error**, so
        `setJustification("centre")` silently draws left — a spelling trap the macro
        language has no way to report.
        """
        from pyfiji.ij1 import image_processor
        from pyfiji.ij1.interpreter import _to_lower_us

        s = _to_lower_us(self.get_string_arg())                   # :1126
        just = image_processor.LEFT_JUSTIFY                       # :1127
        if s == "center":                                         # :1128
            just = image_processor.CENTER_JUSTIFY                 # :1129
        elif s == "right":                                        # :1130
            just = image_processor.RIGHT_JUSTIFY                  # :1131
        self.justification = just                                 # :1132

    def set_font(self) -> None:
        """`setFont()`, `:3180-3205` — **and `:3192` is a precedence trap.**

            String name = getFirstString();
            int size = 0, style = 0;
            if (name.equals("user")) { ...TextRoi defaults...; getRightParen(); }
            else {
                size = (int)getNextArg();
                antialiasedText = IJ.isMacOSX()?true:false || size>=14;
                if (interp.nextToken()==',') {
                    String styles = getLastString().toLowerCase();
                    if (styles.contains("bold")) style += Font.BOLD;
                    if (styles.contains("italic")) style += Font.ITALIC;
                    if (styles.contains("nonscal")) nonScalableText=true;
                    if (styles.contains("anti")) antialiasedText=true;
                    if (styles.contains("non-")||styles.contains("no-")) antialiasedText=false;
                } else interp.getRightParen();
            }
            font = new Font(name, style, size);
            fontSet = false;

        **`cond ? true : false || size>=14` parses as `cond ? true : (false || size>=14)`**
        because `||` binds tighter than `?:` in Java. So on macOS the size test is dead
        and antialiasing is always on, and on Windows — ADR 0001's platform — the whole
        expression is `size>=14`. A reader who grouped it the other way would get
        `(cond ? true : false) || size>=14`, which is the same answer on Windows and the
        *opposite* reading of what the author meant on a Mac. Written out here with the
        grouping Java gives it.

        **`"antialiased"` contains `"anti"` and does not contain `"non-"` or `"no-"`**, so
        `macros/ShowAllLuts.txt:12`'s `setFont("SansSerif", 12, "antialiased")` turns the
        flag **on** at a size where `:3192` had just turned it off. The two style words
        that switch it off are tested after the one that switches it on, so
        `"anti non-"` is off and `"non- anti"` is off too — the order is the chain's, not
        the string's.

        **`style` is `+=` and not `|=`** (`:3195-3196`), which agrees only because
        `Font.BOLD` is 1 and `Font.ITALIC` is 2; a third flag at the same bit would
        double-count.

        `:3184-3189`'s `"user"` arm reads `TextRoi.getDefaultFontName/Size/Style` and
        `TextRoi.isAntialiased` from `ij1/text_roi.py`.
        """
        from pyfiji.ij1 import text_roi
        from pyfiji.ij1.interpreter import _to_lower_us

        name = self.get_first_string()                            # :3181
        size = 0                                                  # :3182
        style = 0                                                 # :3183
        if name == "user":                                        # :3184
            name = text_roi.get_default_font_name()               # :3185
            size = text_roi.get_default_font_size()               # :3186
            style = text_roi.get_default_font_style()             # :3187
            self.antialiasedText = text_roi.is_antialiased()      # :3188
            self.interp.get_right_paren()                         # :3189
        else:                                                     # :3190
            size = _jint(self.get_next_arg())                     # :3191
            # `:3192`, grouped as Java groups it — see the docstring. ADR 0001 is Windows, so
            # `IJ.isMacOSX()` is false and the ternary's false arm is what runs.
            self.antialiasedText = size >= 14                     # :3192
            if self.interp.next_token() == ord(','):              # :3193
                styles = _to_lower_us(self.get_last_string())     # :3194
                if "bold" in styles:                              # :3195
                    style += 1                                    # Font.BOLD
                if "italic" in styles:                            # :3196
                    style += 2                                    # Font.ITALIC
                if "nonscal" in styles:                           # :3197
                    self.nonScalableText = True
                if "anti" in styles:                              # :3198
                    self.antialiasedText = True
                if "non-" in styles or "no-" in styles:           # :3199
                    self.antialiasedText = False
            else:
                self.interp.get_right_paren()                     # :3201
        self.font = (name, style, size)                           # :3203
        self.fontSet = False                                      # :3204

    def _apply_font(self):
        """`setFont(ImageProcessor ip)`, `:1119-1123` — the **other** `setFont`.

            if (font!=null && !fontSet) ip.setFont(font);
            fontSet = true;

        Two methods of one name in one class, and only this one takes an argument. It is
        called by `drawString` and by nothing else in the slice; the flag is what stops
        it re-setting the font on every character of a loop, and `resetImage` clearing
        the flag is what makes it happen again after an image switch.

        Returns the `(family, style, size)` the processor would now be carrying, because
        ADR 0007 has no processor to leave it on. **`None` is ij1's default font and not
        an absence**: `ImageProcessor.setupFontMetrics:1409-1410` installs
        `new Font("SansSerif", Font.PLAIN, 12)` when none has been set, which is why the
        fall-through below spells those three values rather than raising.
        """
        if self.font is not None and not self.fontSet:            # :1120
            self.fontSet = True                                   # :1122
            return self.font                                      # :1121
        self.fontSet = True                                       # :1122
        return self.font if self.font is not None else ("SansSerif", 0, 12)

    def draw_string(self) -> None:
        """`drawString()`, `:1095-1117`.

            interp.getLeftParen();
            String str = getString();
            interp.getComma();
            int x = (int)(interp.getExpression()+0.5);
            interp.getComma();
            int y = (int)(interp.getExpression()+0.5);
            Color background = null;
            if (interp.nextToken()==',') { interp.getComma(); background = getColor(); }
            interp.getRightParen();
            ImageProcessor ip = getProcessor();
            setFont(ip);
            ip.setJustification(justification);
            ip.setAntialiasedText(antialiasedText);
            if (background!=null) ip.drawString(str, x, y, background);
            else ip.drawString(str, x, y);
            updateAndDraw();

        **`(int)(expr+0.5)` is a floor-after-add and not a round** (`:1099`, `:1101`), so
        a negative coordinate goes the wrong way: -1.5 becomes `(int)(-1.0)` = -1 where
        `Math.round` gives -1 as well but -1.6 becomes `(int)(-1.1)` = **-1** against
        `Math.round`'s -2. Spelled as ij1 has it.

        **The four statements after `getProcessor()` are the whole reason this port
        needed a drawing-state block.** ij1 pushes font, justification and antialiasing
        onto the processor and then calls a no-argument `drawString`; ADR 0007's
        `image_processor.draw_string` takes all three as arguments, so the same three
        fields are read here and passed. The colour is `_drawing_color`'s chain, which is
        what `getProcessor()` would have latched.

        **The plane is written back** because `ImagePlus.processor()` is frozen: ij1
        draws in place and this returns a new plane, so the pixels are copied into the
        image the way `ImagePlus.copy` does (`image_plus.py:4310`).

        `:1113`'s four-argument `ip.drawString(str, x, y, background)`
        (`ImageProcessor.java:1530-1558`) fills the string's bounding box with `background`
        before drawing.
        """
        from pyfiji.ij1 import image_processor

        self.interp.get_left_paren()                              # :1096
        text = self.get_string()                                  # :1097
        self.interp.get_comma()                                   # :1098
        x = _jint(self.interp.get_expression() + 0.5)             # :1099
        self.interp.get_comma()                                   # :1100
        y = _jint(self.interp.get_expression() + 0.5)             # :1101
        background = None                                         # :1102
        if self.interp.next_token() == ord(','):                  # :1103
            self.interp.get_comma()                               # :1104
            background = self.get_color()                         # :1105
        self.interp.get_right_paren()                             # :1107
        imp = self.get_image()                                    # :1108, getProcessor
        plane = imp.processor()
        family, style, size = self._apply_font()                  # :1109
        out, _ = image_processor.draw_string(                     # :1113, :1115
            plane, text, x, y, size,
            style=_FONT_STYLES[style],
            antialiased=self.antialiasedText,                     # :1111
            color=self._drawing_color(plane),
            justification=self.justification,                     # :1110
            family=family,
            background=background,
            raw_value=self._drawing_raw_value(plane))
        imp.plane()[...] = out.pixels
        self.update_and_draw()                                    # :1116

    def set_batch_mode(self) -> None:
        """`setBatchMode()`, `:3444-3504` — **four arms and a boolean.**

            boolean enterBatchMode = false; String sarg = null;
            interp.getLeftParen();
            if (isStringArg()) sarg = getString();
            else { double arg = interp.getBooleanExpression();
                   interp.checkBoolean(arg); enterBatchMode = arg==1.0; }
            interp.getRightParen();
            if (!interp.isBatchMode()) interp.calledMacro = false;
            resetImage();
            if (enterBatchMode) {
                if (interp.isBatchMode()) return;
                interp.setBatchMode(true);
                ImagePlus tmp = WindowManager.getTempCurrentImage();
                if (tmp!=null) Interpreter.addBatchModeImage(tmp);
                return; }
            IJ.showProgress(0, 0);
            ImagePlus imp2 = WindowManager.getCurrentImage();
            WindowManager.setTempCurrentImage(null);
            if (sarg==null) { interp.setBatchMode(false); roiManager = null;
                              displayBatchModeImage(imp2); }
            else if (sarg.equalsIgnoreCase("show")) { ... }
            else if (sarg.equalsIgnoreCase("hide")) { ... }
            else { ...walk imageTable, display all... }

        **`:3456-3457` runs before any of the four arms and is the strangest statement in
        the method**: *leaving* batch mode off clears `calledMacro`, which is the flag
        `Interpreter.finishUp:2069` reads to decide whether to tear batch mode down. So
        a `setBatchMode(false)` in a macro that was *not* in batch mode promotes that
        macro to a top-level one for teardown purposes. Transcribed because it is
        reachable from `macros/ShowAllLuts.txt:36`'s own `setBatchMode(false)`.

        **The order on the way out is display-then-clear** (`:3473` before... no: `:3471`
        clears and `:3473` displays) — and that is the one order that *works*, because
        `Interpreter.setBatchMode(false)` throws the image table away (`:2185`) and
        `displayBatchModeImage` takes the image it was handed at `:3468`, before the
        clear. The multi-image arm at `:3495-3502` has to call `setBatchMode(false)`
        first for the same reason and then walks a `Vector v` it captured at `:3492`.

        `displayBatchModeImage` (`:3506-3518`) is `imp2.show()` for an image with no
        window and `win.show()` plus `updateAndDraw()` for one that has a hidden one;
        the ROI round trip at `:3515-3516` re-runs `setRoi`'s processor hand-off.

        NOT TRANSCRIBED: `roiManager = null` (`:3472`, `:3496`), the batch-mode
        `RoiManager` — `ij.plugin.frame.RoiManager` is its own `command_survey` mechanism
        name.
        """
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import Interpreter
        from pyfiji.ij1.window_manager import WindowManager

        enter_batch_mode = False                                  # :3445
        sarg = None                                               # :3446
        self.interp.get_left_paren()                              # :3447
        if self.is_string_arg():                                  # :3448
            sarg = self.get_string()                              # :3449
        else:
            arg = self.interp.get_boolean_expression()            # :3451
            self.interp.check_boolean(arg)                        # :3452
            enter_batch_mode = arg == 1.0                         # :3453
        self.interp.get_right_paren()                             # :3455
        if not Interpreter.is_batch_mode():                       # :3456
            self.interp.calledMacro = False                       # :3457
        self.reset_image()                                        # :3458
        if enter_batch_mode:                                      # :3459
            if Interpreter.is_batch_mode():                       # :3460
                return
            Interpreter.set_batch_mode(True)                      # :3461
            tmp = WindowManager.temp_current_image                # :3462
            if tmp is not None:                                   # :3463
                Interpreter.add_batch_mode_image(tmp)             # :3464
            return                                                # :3465
        IJ.show_progress_index(0, 0)                              # :3467
        imp2 = WindowManager.current_image                        # :3468
        WindowManager.set_temp_current_image(None)                # :3469
        if sarg is None:                                          # :3470
            Interpreter.set_batch_mode(False)                     # :3471
            # `:3472`'s `roiManager = null` — see the docstring.
            self._display_batch_mode_image(imp2)                  # :3473
        elif sarg.lower() == "show":                              # :3474
            if imp2 is not None:                                  # :3475
                Interpreter.remove_batch_mode_image(imp2)         # :3476
                Interpreter.set_temp_show_mode(True)              # :3477
                self._display_batch_mode_image(imp2)              # :3478
                Interpreter.set_temp_show_mode(False)             # :3479
        elif sarg.lower() == "hide":                              # :3481
            Interpreter.set_batch_mode(True)                      # :3482
            if imp2 is not None:                                  # :3483
                win = imp2.get_window()                           # :3484
                if win is not None:                               # :3485
                    imp2.hide()                                   # :3486
                    Interpreter.add_batch_mode_image(imp2)        # :3487
                IJ.select_window(imp2.id)                         # :3489
        else:
            v = Interpreter.imageTable                            # :3492
            if v is None:                                         # :3493
                return
            c_imp = imp2                                          # :3494
            Interpreter.set_batch_mode(False)                     # :3495
            # `:3496`'s `roiManager = null` — see the docstring.
            for imp2 in list(v):                                  # :3497-3501
                if imp2 is not None and imp2 is not c_imp:        # :3499
                    self._display_batch_mode_image(imp2)          # :3500
            self._display_batch_mode_image(c_imp)                 # :3502

    def _display_batch_mode_image(self, imp2) -> None:
        """`displayBatchModeImage(ImagePlus)`, `:3506-3518`.

            if (imp2!=null) {
                ImageWindow win = imp2.getWindow();
                if (win==null) imp2.show();
                else { if (!win.isVisible()) win.show(); imp2.updateAndDraw(); }
                Roi roi = imp2.getRoi();
                if (roi!=null) imp2.setRoi(roi);
            }

        **The ROI round trip at `:3515-3516` is not a no-op**: `setRoi` hands the
        selection's bounds to the processor and fires `RoiListener.CREATED`, neither of
        which happened while the image was hidden. It is `ImagePlus.setRoi`'s only caller
        in this class.

        NOT TRANSCRIBED: `:3512`'s `win.show()` for an image whose window exists and is
        hidden, which is the `"hide"` arm's counterpart and wants the same absent half.
        """
        if imp2 is None:                                          # :3507
            return
        win = imp2.get_window()                                   # :3508
        if win is None:                                           # :3509
            imp2.show()                                           # :3510
        else:
            # `:3512`'s `if (!win.isVisible()) win.show()` — see the docstring.
            imp2.update_and_draw()                                # :3513
        roi = imp2.roi                                            # :3515
        if roi is not None:                                       # :3516
            imp2.set_roi(roi)

    def new_image(self) -> None:
        """`newImage()`, `:3558-3581`.

            String title = getFirstString();
            String type = getNextString();
            int width = (int)getNextArg();
            int height = (int)getNextArg();
            int depth = (int)getNextArg();
            int c=-1, z=-1, t=-1;
            if (interp.nextToken()==')') interp.getRightParen();
            else { c = depth; z = (int)getNextArg(); t = (int)getLastArg(); }
            if (width<1 || height<1) interp.error("Width or height < 1");
            if (c<0) IJ.newImage(title, type, width, height, depth);
            else { ImagePlus imp = IJ.createImage(title,type,width,height,c,z,t); imp.show(); }
            resetImage();

        **The fifth argument changes meaning when there is a seventh** (`:3568`): `depth`
        is the stack size in the five-argument form and the *channel count* in the
        seven-argument one, and the method reassigns it rather than re-reading. So
        `newImage(t, ty, w, h, 3)` is a three-slice stack and `newImage(t, ty, w, h, 3,
        4, 5)` is a 3x4x5 hyperstack.

        **The size check is after all seven arguments are parsed** (`:3572`), so a macro
        with a bad width still consumes its whole argument list before erroring.

        `macros/ShowAllLuts.txt:7-8` takes the five-argument arm twice, for
        `"8-bit Ramp"` and `"RGB White"` — the two type strings `IJ.create_image`'s
        else-if chain at `ij.py:2198-2206` reads.
        """
        from pyfiji.ij1.ij import IJ

        title = self.get_first_string()                           # :3559
        type_string = self.get_next_string()                      # :3560
        width = _jint(self.get_next_arg())                        # :3561
        height = _jint(self.get_next_arg())                       # :3562
        depth = _jint(self.get_next_arg())                        # :3563
        c = -1                                                    # :3564
        if self.interp.next_token() == ord(')'):                  # :3565
            self.interp.get_right_paren()                         # :3566
        else:
            c = depth                                             # :3568
            z = _jint(self.get_next_arg())                        # :3569
            t = _jint(self.get_last_arg())                        # :3570
        if width < 1 or height < 1:                               # :3572
            self.interp.error("Width or height < 1")              # :3573
        if c < 0:                                                 # :3574
            IJ.new_image(title, type_string, width, height, depth)   # :3575
        else:
            imp = IJ.create_image_hyperstack(                     # :3577
                title, type_string, width, height, c, z, t)
            imp.show()                                            # :3578
        self.reset_image()                                        # :3580

    # -- the five `macros/InvertAllLuts.txt` statements, #586 -----------------------------

    def requires(self) -> None:
        """`requires`, `:1181-1184` — `if (IJ.versionLessThan(getStringArg())) interp.done
        = true`.

        **The comparison is `String.compareTo` and not a version parse** (`IJ.java:1239`),
        so `requires("1.6")` fails on 1.54p: `"1.54p".compareTo("1.6")` is negative because
        `'5' < '6'` at index 2, and the digits after it are never read. The macro this row
        runs asks for `1.53o`, which passes for the same character-by-character reason and
        not because 53 is less than 54.

        `done = true` and **no raise**: the macro stops where it stands with everything it
        has already done left standing, and `IJ.error` has written the sentence. That is
        `macro-reference.tsv`'s `builtin:req_ten`, whose `v` comes back NaN because the
        assignment after the call never ran.
        """
        from pyfiji.ij1.ij import IJ

        if IJ.version_less_than(self.get_string_arg()):
            self.interp.done = True

    def update_display(self) -> None:
        """`updateDisplay`, `:1087-1093`.

            if (updateNeeded && WindowManager.getImageCount()>0) {
                ImagePlus imp = getImage();
                imp.updateAndDraw();
                updateNeeded = false;
            }

        **The flag is not what this method's body makes it look like.** `setLut:2040`
        clears `updateNeeded`, so read alone this is a no-op on the statement that follows
        a `setLut` — which is exactly `macros/InvertAllLuts.txt:42`. It is not, because the
        **dispatcher** sets the flag back (`do_function`'s `:124` arm, which is also where
        the parentheses are eaten). So a macro's `updateDisplay()` always redraws, and the
        flag exists for the *other* caller: `Interpreter.finishUp:2067` calls this method
        on every macro's way out, and the flag is what stops that redrawing a window
        `setLut` has already redrawn.

        A reader who followed the method and not the `case` label would state the opposite,
        and nothing about the method says to look. The image-count test is the second
        conjunct and it is a guard: `getImage()` would raise *"There are no images open"*
        where ij1 returns quietly from a macro that closed everything.
        """
        from pyfiji.ij1.window_manager import WindowManager

        # `getImageCount()` and not `len(images)`: it counts the batch table and the temp
        # current image as well, which is the difference between a `setBatchMode(true)`
        # macro's `updateDisplay()` redrawing and silently returning
        # ([#612](https://github.com/aseeber/PyFiji/issues/612)).
        if self.updateNeeded and WindowManager.get_image_count() > 0:
            self.get_image().update_and_draw()
            self.updateNeeded = False

    def get_dimensions(self) -> None:
        """`getDimensions`, `:5107-5120` — five variables, in `ImagePlus.getDimensions`'
        order: width, height, channels, slices, frames.

        Five `getVariable` calls and not an argument list, which is why the arity error
        for this built-in is a missing comma rather than a count.
        """
        width = self.get_first_variable()
        height = self.get_next_variable()
        channels = self.get_next_variable()
        slices = self.get_next_variable()
        frames = self.get_last_variable()
        dim = self.get_image().dimensions()
        width.set_value(float(dim[0]))
        height.set_value(float(dim[1]))
        channels.set_value(float(dim[2]))
        slices.set_value(float(dim[3]))
        frames.set_value(float(dim[4]))

    def get_lut(self) -> None:
        """`getLut`, `:1989-2013` — the three channel ramps as three arrays of **unsigned**
        bytes.

        `Variable(byte[])` at `Variable.java:38-42` is `new Variable(array[i]&255)`, so the
        macro sees 0..255 and never a negative. A port that handed back signed values would
        make `255-reds[i]` — the first statement of the macro's inner loop — produce 256 for
        every entry above 127, and the LUT digest would be wrong for half the palette.

        `imp.isComposite()` (`:1994-1995`) reads `CompositeImage.getChannelLut`; a
        `ColorProcessor` is ij1's own error at `:1999`; and `cm.getMapSize()` is the
        palette's own length here, so a LUT shorter than 256 comes back short exactly as
        it does there.
        """
        reds = self.get_first_array_variable()
        greens = self.get_next_array_variable()
        blues = self.get_last_array_variable()
        imp = self.get_image()
        from pyfiji.ij1 import image_plus

        if imp.composite:                                         # :1994-1995
            from pyfiji.ij1 import composite_image

            palette = composite_image.get_channel_lut(imp).palette  # :1995
        else:
            if imp.image_type == image_plus.COLOR_RGB:            # :1999-2000
                self.interp.error("Non-RGB image expected")
            palette = imp.color_model.palette                     # :2001
        reds.set_array([Variable(0, float(int(palette[i, 0])), None)
                        for i in range(len(palette))])
        greens.set_array([Variable(0, float(int(palette[i, 1])), None)
                          for i in range(len(palette))])
        blues.set_array([Variable(0, float(int(palette[i, 2])), None)
                         for i in range(len(palette))])

    def set_lut(self) -> None:
        """`setLut`, `:2015-2041`.

        **`(byte)reds[i]` at `:2032` is a Java double-to-byte cast and it is two steps.**
        The double narrows to an `int` first — toward zero, *saturating* at
        ±2147483647/-2147483648 rather than wrapping — and the `int` then keeps its low
        eight bits. So 255.9 is 255, 256 is 0, -1 is 255, `1e10` is 255 (saturates high,
        and 0x7FFFFFFF's low byte is 0xFF) and `-1e10` is **0** (saturates low, and
        0x80000000's low byte is 0x00). Four of those five would come out differently under
        a modulo, a clamp, or Python's own `int()`; `macro-reference.tsv`'s
        `builtin:setlut_cast` and `setlut_cast5` are the five.

        **And this is the statement that clears the threshold.**
        `ImageProcessor.setColorModel:196` sets `minThreshold = NO_THRESHOLD`, which is why
        `command-effects.tsv:169` records `img.thr=51-199>none` for a command that only
        ever talks about colours. `image_processor.set_color_model` carries that already,
        for thirteen `Image ▸ Lookup Tables` rows; this row is the fourteenth reader.

        `imp.updateAndDraw()` and `updateNeeded=false` at `:2039-2040` are the pair
        `update_display` above reads.
        """
        import numpy as np

        from pyfiji.ij1 import image_processor, lut as lut_module

        reds = self.get_first_array()
        greens = self.get_next_array()
        blues = self.get_last_array()
        length = len(reds)
        if len(greens) != length or len(blues) != length:         # :2021-2022
            self.interp.error("Arrays are not the same length")
        imp = self.get_image()
        if imp.bit_depth == 24:                                 # :2024-2025
            self.interp.error("Non-RGB image expected")
        palette = np.empty((length, 3), dtype=np.uint8)
        for i in range(length):                                   # :2030-2034
            palette[i, 0] = _jbyte(reds[i])
            palette[i, 1] = _jbyte(greens[i])
            palette[i, 2] = _jbyte(blues[i])
        new_lut = lut_module.Lut(palette)                         # :2034
        if imp.composite:                                         # :2035-2036
            from pyfiji.ij1 import composite_image

            composite_image.set_current_channel_lut(imp, new_lut) # :2036
        else:
            image_processor.set_color_model(imp, new_lut)         # :2038
        imp.update_and_draw()                                     # :2039
        self.updateNeeded = False                                 # :2040

    def is_(self) -> float:
        """`is`, `:4862-4906` — one string argument, nineteen states, **matched by
        substring**.

        The name carries a trailing underscore because `is` is a Python keyword; the
        built-in's own spelling is in `macro_constants.FUNCTION_NAMES` and is what a
        refusal prints.

        The argument is lower-cased through `Locale.US` and then tested with `contains` and
        `indexOf`, so `is("Inverting LUT")` and `is("lut inverted")` are the same question,
        and `is("batch mode")`, `is("batch")` and `is("rebatched")` are all the batch-mode
        one. Four cases of `macro-reference.tsv`'s `builtin` group drive both spellings on
        an image whose answer is *true*, because on a default LUT every spelling answers 0
        and the three cases would agree for a reason that is not the matching.

        **The ordering is the transcription.** `locked` is an `equals`; the rest are
        `contains`/`indexOf` in source order, so `inverty` would be caught by the
        `invert`+`lut` test if it held a `lut` — it does not — and `area`/`line`/`fft`/
        `global` are `startsWith` and come last. A port that reordered them would answer
        differently for a string that matches two.
        """
        from pyfiji.ij1 import image_processor
        from pyfiji.ij1.interpreter import Interpreter, _to_lower_us

        arg = _to_lower_us(self.get_string_arg())
        if arg == "locked":
            return 1.0 if self.get_image().locked else 0.0
        if "invert" in arg and "lut" in arg:
            return 1.0 if self.get_image().is_inverted_lut() else 0.0
        if "hyper" in arg:
            return 1.0 if self.get_image().is_hyperstack() else 0.0
        if "batch" in arg:
            return 1.0 if Interpreter.is_batch_mode() else 0.0
        if "applet" in arg:
            # `IJ.getApplet()` — ij1's own applet hook, which has no counterpart at all in
            # a desktop port and is **always null** on the fidelity target too
            # (`IJ.java`'s `applet` is set only by `ImageJApplet`). Answered `false`
            # rather than refused, because that is the measurement and not a guess.
            return 0.0
        if "virtual" in arg:
            return 1.0 if self.get_image().planes.is_virtual() else 0.0
        if "composite" in arg:
            return 1.0 if self.get_image().composite else 0.0
        if "caps" in arg:
            return 1.0 if _get_caps_lock_state() else 0.0
        if "change" in arg:
            return 1.0 if self.get_image().changes else 0.0
        if "binary" in arg:
            return 1.0 if image_processor.is_binary(self._get_plane()) else 0.0
        if "grayscale" in arg:
            # `ImageProcessor.isGrayscale:323-325` is `!isColorLut()`, which is the whole
            # of it — the palette test, not the bit depth. An RGB image is grayscale by
            # this rule, because a `ColorProcessor` has no index colour model.
            return 0.0 if self.get_image().is_color_lut() else 1.0
        if arg.startswith("global"):
            # `:4888` — `ImagePlus.getStaticGlobalCalibration()!=null`, which is
            # `Analyze ▸ Set Scale...`' *Global* box. That static is one ij1 has and this
            # port has not, and `image_plus.copy_scale` and `slicer.py:370` already read
            # it as a constant `false`; this is the third reader and it agrees with them.
            # Answered rather than refused because `false` is the measurement — the
            # reference's `builtin:is_global` is 0 for the same reason it is 0 here.
            return 0.0
        if "animated" in arg:
            # `:4890-4893` — `win!=null && (win instanceof StackWindow) &&
            # ((StackWindow)win).getAnimate()`. The middle conjunct has no counterpart:
            # `ij1/` may not name a window class (ADR 0002), so #94 moved the flag onto
            # the image, where `Animator`'s loop condition already had to read it. So an
            # image with a window answers its flag and one without answers `false`, which
            # is the same partition ij1 draws one class over.
            imp = self.get_image()
            return 1.0 if (imp.win is not None and imp.get_animate()) else 0.0
        if arg == "inverty":
            return 1.0 if self.get_image().calibration.get_invert_y() else 0.0
        if arg.startswith("area"):
            roi = self.get_image().roi
            return 1.0 if (roi is not None and roi.is_area()) else 0.0
        if arg.startswith("line"):
            roi = self.get_image().roi
            return 1.0 if (roi is not None and roi.is_line()) else 0.0
        if arg.startswith("fft"):
            return 1.0 if self.get_image().get_property("FHT") is not None else 0.0
        self.interp.error("Invalid argument")                     # :4904
        return 0.0

    #: `:5328-5425`'s members this slice answers, in ij1's own order. Declared as data so a
    #: reader finding a member absent below can tell a refusal from an oversight —
    #: `sync_windows.CONTROL_CHECKBOXES`' rule.
    STACK_MEMBERS = (
        "size", "isHyperstack", "isHyperStack", "getDimensions",
        "stopOrthoViews", "startOrthoViews", "getOrthoViewsID",
        "getOrthoViewsIDs", "setOrthoViews", "getOrthoViews",
        "setPosition", "setChannel", "setSlice", "setFrame", "getPosition",
        "getFrameRate", "setFrameRate", "getFrameInterval", "setFrameInterval",
        "setTUnit", "setXUnit", "setYUnit", "setZUnit", "getUnits", "setUnits",
        "setDimensions", "setDisplayMode", "getDisplayMode",
        "setActiveChannels", "getActiveChannels", "toggleChannel",
        "swap", "getStatistics",
    )

    STACK_MEMBERS_ABSENT = ()

    def do_stack(self) -> float:
        """`doStack`, `:5328-5425` — `Stack.<member>`, dispatched on the word after the dot.

        **Every arm answers `Double.NaN` except the three that are questions**, and that is
        not decoration: `Stack` is a `NUMERIC_FUNCTION`, so `Stack.setChannel(1);` as a
        statement goes through `doStatement`'s print arm into `getFactor`, and the NaN is
        what `doStatement:337` drops unlogged. Same mechanism as `Property.set`, one band
        over — see `get_variable_function`.

        **The `getImage()` at `:5360` is a seam.** Seven members are answered *above* it —
        `size`, the two spellings of `isHyperstack`, `getDimensions` and the four ortho-view
        ones — and `getDimensions` reaches an image only through its own body. So
        `Stack.size` on no open image errors from a different line than
        `Stack.setChannel(1)` does, which is ij1's arrangement and not a tidying.

        **And `:5402-5405`'s `Stack required` gates the eight hyperstack, display-mode,
        active-channel, swap and statistics members below it.** A single-slice image can
        still ask `size`, `isHyperstack`, `getDimensions`, `setPosition`/`getPosition` and
        `setChannel`/`setSlice`/`setFrame`; the eight members at `:5406-5421` require a
        multi-slice stack.
        """
        self.interp.get_token()
        if self.interp.token != ord('.'):
            self.interp.error("'.' expected")
        self.interp.get_token()
        if self.interp.token not in (mc.WORD, mc.PREDEFINED_FUNCTION):
            self.interp.error("Function name expected: ")
        name = self.interp.tokenString
        nan = float("nan")
        if name == "size":                                        # :5336-5337
            return float(self.get_image().stack_size())
        if name in ("isHyperstack", "isHyperStack"):              # :5338-5339
            return 1.0 if self.get_image().is_hyperstack() else 0.0
        if name == "getDimensions":                               # :5340-5342
            self.get_dimensions()
            return nan
        if name in ("stopOrthoViews", "startOrthoViews", "getOrthoViewsID",
                    "getOrthoViewsIDs", "setOrthoViews", "getOrthoViews"):
            from pyfiji.ij1.orthogonal_views import Orthogonal_Views

            if name == "stopOrthoViews":                          # :5343-5346
                self.interp.get_parens()
                Orthogonal_Views.stop()
                return nan
            if name == "startOrthoViews":                         # :5347-5350
                self.interp.get_parens()
                Orthogonal_Views.start()
                return nan
            if name == "getOrthoViewsID":                         # :5351-5353
                self.interp.get_parens()
                return float(Orthogonal_Views.get_image_id())
            if name == "getOrthoViewsIDs":                        # :5354-5355, :5437-5446
                xy = self.get_first_variable()
                xz = self.get_next_variable()
                yz = self.get_last_variable()
                ids = Orthogonal_Views.get_image_ids()
                xy.set_value(float(ids[0]))
                xz.set_value(float(ids[1]))
                yz.set_value(float(ids[2]))
                return nan
            if name == "setOrthoViews":                           # :5356-5357, :5427-5435
                x = _jint(self.get_first_arg())
                y = _jint(self.get_next_arg())
                z = _jint(self.get_last_arg())
                ov = Orthogonal_Views.get_instance()
                if ov is not None:
                    ov.set_cross_loc(x, y, z)
                return nan
            # name == "getOrthoViews"                             # :5358-5359, :5448-5460
            vx = self.get_first_variable()
            vy = self.get_next_variable()
            vz = self.get_last_variable()
            ov = Orthogonal_Views.get_instance()
            loc = ov.get_cross_loc() if ov is not None else [0, 0, 0]
            vx.set_value(float(loc[0]))
            vy.set_value(float(loc[1]))
            vz.set_value(float(loc[2]))
            return nan
        imp = self.get_image()                                    # :5360
        if name == "setPosition":                                 # :5361-5364
            self.set_position(imp)
            return nan
        if name == "setChannel":                                  # :5365-5368
            imp.set_position(java_math.cast_int(self.get_arg()),
                             imp.position[1], imp.position[2])
            return nan
        if name == "setSlice":                                    # :5369-5372
            imp.set_position(imp.position[0],
                             java_math.cast_int(self.get_arg()), imp.position[2])
            return nan
        if name == "setFrame":                                    # :5373-5376
            imp.set_position(imp.position[0], imp.position[1],
                             java_math.cast_int(self.get_arg()))
            return nan
        if name == "getPosition":                                 # :5377-5380
            self.get_position(imp)
            return nan
        cal = imp.calibration                                     # :5381
        if cal is None:
            from pyfiji.ij1 import image_plus
            from pyfiji.ij1.calibration import Calibration

            cal = Calibration(bit_depth=image_plus.BIT_DEPTH[imp.image_type])
            imp.calibration = cal
        if name == "getFrameRate":                                # :5382-5383
            self.interp.get_parens()
            return float(cal.fps)
        if name == "setFrameRate":                                # :5384-5385
            cal.fps = self.get_arg()
            return nan
        if name == "getFrameInterval":                            # :5386-5387
            self.interp.get_parens()
            return float(cal.frame_interval)
        if name == "setFrameInterval":                            # :5388-5389
            cal.frame_interval = self.get_arg()
            return nan
        if name == "setTUnit":                                    # :5390-5391
            cal.set_time_unit(self.get_string_arg())
            return nan
        if name == "setXUnit":                                    # :5392-5393
            cal.set_x_unit(self.get_string_arg())
            return nan
        if name == "setYUnit":                                    # :5394-5395
            cal.set_y_unit(self.get_string_arg())
            return nan
        if name == "setZUnit":                                    # :5396-5397
            cal.set_z_unit(self.get_string_arg())
            return nan
        if name == "getUnits":                                    # :5398-5399
            self.get_stack_units(cal)
            return nan
        if name == "setUnits":                                    # :5400-5401
            self.set_stack_units(imp)
            return nan
        if imp.stack_size() == 1:                                 # :5402-5405
            self.interp.error("Stack required")
            return nan
        if name == "setDimensions":                               # :5406-5407
            self.set_dimensions(imp)
        elif name == "setDisplayMode":                            # :5408-5409
            self.set_display_mode(imp, self.get_string_arg())
        elif name == "getDisplayMode":                            # :5410-5411
            self.get_display_mode(imp)
        elif name == "setActiveChannels":                         # :5412-5413
            self.set_active_channels(imp, self.get_string_arg())
        elif name == "getActiveChannels":                         # :5414-5415
            self.get_active_channels(imp)
        elif name == "toggleChannel":                             # :5416-5417
            self.toggle_channel(imp, java_math.cast_int(self.get_arg()))
        elif name == "swap":                                      # :5418-5419
            self.swap_stack_images(imp)
        elif name == "getStatistics":                             # :5420-5421
            self.get_stack_statistics(imp, True)
        else:                                                     # :5422-5423
            self.interp.error("Unrecognized Stack function")
        return nan

    def set_position(self, imp) -> None:
        """`setPosition(ImagePlus)`, `:5617-5622`."""
        channel = java_math.cast_int(self.get_first_arg())
        slice_ = java_math.cast_int(self.get_next_arg())
        frame = java_math.cast_int(self.get_last_arg())
        imp.set_position(channel, slice_, frame)

    def get_position(self, imp) -> None:
        """`getPosition(ImagePlus)`, `:5603-5615`.

        `if (c*z*t > getStackSize()) {c=1; z=getCurrentSlice(); t=1;}` is the repair arm,
        and it is a **product** test rather than a per-axis one: it fires for a position
        that is legal on each axis separately but names a plane the stack does not have,
        which is what a `setDimensions` that shrank the stack leaves behind.
        """
        channel = self.get_first_variable()
        slice_ = self.get_next_variable()
        frame = self.get_last_variable()
        c, z, t = imp.position
        if c * z * t > imp.stack_size():                          # :5610-5611
            c, z, t = 1, imp.current_slice, 1
        channel.set_value(float(c))
        slice_.set_value(float(z))
        frame.set_value(float(t))

    def get_stack_units(self, cal) -> None:
        """`getStackUnits(Calibration)`, `:5462-5473`."""
        x = self.get_first_variable()                             # :5463
        y = self.get_next_variable()                              # :5464
        z = self.get_next_variable()                              # :5465
        t = self.get_next_variable()                              # :5466
        v = self.get_last_variable()                              # :5467
        x.set_string(cal.get_x_unit())                            # :5468
        y.set_string(cal.get_y_unit())                            # :5469
        z.set_string(cal.get_z_unit())                            # :5470
        t.set_string(cal.get_time_unit())                         # :5471
        v.set_string(cal.value_unit)                              # :5472

    def set_stack_units(self, imp) -> None:
        """`setStackUnits(ImagePlus)`, `:5475-5483`."""
        cal = imp.calibration                                     # :5476
        if cal is None:
            from pyfiji.ij1 import image_plus
            from pyfiji.ij1.calibration import Calibration

            cal = Calibration(bit_depth=image_plus.BIT_DEPTH[imp.image_type])
            imp.calibration = cal
        cal.set_x_unit(self.get_first_string())                   # :5477
        cal.set_y_unit(self.get_next_string())                    # :5478
        cal.set_z_unit(self.get_next_string())                    # :5479
        cal.set_time_unit(self.get_next_string())                 # :5480
        cal.set_value_unit(self.get_last_string())                # :5481
        imp.repaint_window()                                      # :5482

    def set_dimensions(self, imp) -> None:
        """`setDimensions(ImagePlus)`, `:5624-5630`."""
        c = java_math.cast_int(self.get_first_arg())              # :5625
        z = java_math.cast_int(self.get_next_arg())               # :5626
        t = java_math.cast_int(self.get_last_arg())               # :5627
        stack_size = imp.stack_size()
        if c < 1 or z < 1 or t < 1 or c * z * t != stack_size:
            self.interp.error(
                f"channels*slices*frames ({c}*{z}*{t}) != stack size ({stack_size})")
        imp.set_dimensions(c, z, t)                               # :5628
        if imp.win is None:                                       # :5629
            imp.open_as_hyperstack = True

    def set_display_mode(self, imp, mode: str) -> None:
        """`setDisplayMode(ImagePlus, String)`, `:5551-5566`."""
        from pyfiji.ij1 import composite_image
        from pyfiji.ij1.interpreter import _to_lower_us

        mode = _to_lower_us(mode)                                 # :5552
        if not imp.composite:                                     # :5553-5554
            self.interp.error("Composite image required")
        m = -1                                                    # :5555
        if mode == "composite":                                   # :5556-5557
            m = composite_image.COMPOSITE
        elif mode == "color":                                     # :5558-5559
            m = composite_image.COLOR
        elif mode.startswith("gray"):                             # :5560-5561
            m = composite_image.GRAYSCALE
        if m == -1:                                               # :5562-5563
            self.interp.error("Invalid mode")
        composite_image.set_mode(imp, m)                          # :5564
        composite_image.update_image(imp)
        imp.update_and_draw()                                     # :5565

    def get_display_mode(self, imp) -> None:
        """`getDisplayMode(ImagePlus)`, `:5595-5601`."""
        from pyfiji.ij1 import composite_image

        v = self.get_variable_arg()                               # :5596
        mode = ""                                                 # :5597
        if imp.composite:                                         # :5598-5599
            mode = composite_image.mode_as_string(imp)
        v.set_string(mode)                                        # :5600

    def set_active_channels(self, imp, channels: str) -> None:
        """`ImagePlus.setActiveChannels(String)`, `ImagePlus.java:368-380`, called at `:5413`."""
        from pyfiji.ij1 import channels as channels_mod, composite_image

        if not imp.composite:                                     # ImagePlus.java:369-370
            return
        active = composite_image.get_active_channels(imp)         # ImagePlus.java:371
        for i in range(len(active)):                              # ImagePlus.java:372-377
            active[i] = len(channels) > i and channels[i] == "1"
        composite_image.update_image(imp)
        imp.update_and_draw()                                     # ImagePlus.java:378
        channels_mod.update_channels()                            # ImagePlus.java:379

    def get_active_channels(self, imp) -> None:
        """`getActiveChannels(ImagePlus)`, `:5521-5536`."""
        from pyfiji.ij1 import composite_image

        if not imp.composite:                                     # :5522-5523
            self.interp.error("Composite image required")
        active = composite_image.get_active_channels(imp)         # :5524
        n_channels = imp.n_channels                               # :5527
        chars = [
            "1" if (i < n_channels and active[i]) else "0"        # :5528-5533
            for i in range(len(active))
        ]
        channels = self.get_variable_arg()                        # :5534
        channels.set_string("".join(chars))                       # :5535

    def toggle_channel(self, imp, channel: int) -> None:
        """`toggleChannel(ImagePlus, int)`, `:5538-5549`."""
        from pyfiji.ij1 import channels as channels_mod, composite_image

        if not imp.composite:                                     # :5539-5540
            self.interp.error("Composite image required")
        if channel < 1 or channel > imp.n_channels:               # :5541-5542
            self.interp.error(f"Invalid channel: {channel}")
        if imp.display_mode != composite_image.COMPOSITE:         # :5543-5544
            composite_image.set_mode(imp, composite_image.COMPOSITE)
        active = composite_image.get_active_channels(imp)         # :5545
        if channel <= len(active):                                # :5546
            active[channel - 1] = not active[channel - 1]
        composite_image.update_image(imp)
        imp.update_and_draw()                                     # :5547
        channels_mod.update_channels()                            # :5548

    def swap_stack_images(self, imp) -> None:
        """`swapStackImages(ImagePlus)`, `:5568-5593`."""
        from pyfiji.ij1 import composite_image, image_plus, image_stack

        n1 = java_math.cast_int(self.get_first_arg())             # :5569
        n2 = java_math.cast_int(self.get_last_arg())              # :5570
        stack = image_stack.stack_of(imp)                         # :5571
        size = stack.size()                                       # :5572
        if n1 < 1 or n1 > size or n2 < 1 or n2 > size:            # :5573-5574
            self.interp.error("Argument out of range")
        pixels1 = stack.get_pixels(n1).copy()                     # :5575
        pixels2 = stack.get_pixels(n2).copy()
        label = stack.get_slice_label(n1)                         # :5576
        if n1 != n2:
            p1 = imp.plane(*imp.position_from_index(n1))
            p2 = imp.plane(*imp.position_from_index(n2))
            if p1.flags.writeable and p2.flags.writeable:
                p1[...] = pixels2
                p2[...] = pixels1
                stack.set_pixels(p1, n1)                          # :5577
                stack.set_pixels(p2, n2)                          # :5579
            else:
                stack.set_pixels(pixels2, n1)                     # :5577
                stack.set_pixels(pixels1, n2)                     # :5579
                imp.planes = image_plus.ArrayPlanes(
                    stack.volume().reshape(
                        imp.n_frames, imp.n_slices, imp.n_channels,
                        imp.height, imp.width))
        stack.set_slice_label(stack.get_slice_label(n2), n1)      # :5578
        stack.set_slice_label(label, n2)                          # :5580
        imp.slice_labels = (list(stack.labels)
                            if any(lbl is not None for lbl in stack.labels) else None)
        current = imp.current_slice                               # :5581
        if imp.composite:                                         # :5582-5590
            if imp.display_mode == composite_image.COMPOSITE:
                composite_image.reset(imp)                        # :5585
                composite_image.update_image(imp)
                imp.update_and_draw()                             # :5586
                imp.repaint_window()                              # :5587
                return
        if n1 == current or n2 == current:                        # :5591-5592
            image_stack.set_stack(imp, stack)
            if imp.composite:
                composite_image.update_image(imp)

    def get_stack_statistics(self, imp, calibrated: bool) -> None:
        """`getStackStatistics(ImagePlus, boolean)`, `:5485-5519`."""
        from pyfiji.ij1 import image_statistics

        count = self.get_first_variable()                         # :5486
        mean = min_ = max_ = std = hist = None                    # :5487
        self.interp.get_token()                                   # :5489
        arg = 1                                                   # :5490
        while self.interp.token == ord(','):                      # :5491
            arg += 1                                              # :5492
            if arg == 2:                                          # :5494
                mean = self.get_variable()
            elif arg == 3:                                        # :5495
                min_ = self.get_variable()
            elif arg == 4:                                        # :5496
                max_ = self.get_variable()
            elif arg == 5:                                        # :5497
                std = self.get_variable()
            elif arg == 6:                                        # :5498
                hist = self.get_array_variable()
            else:                                                 # :5499
                self.interp.error("')' expected")
            self.interp.get_token()                               # :5501
        if self.interp.token != ord(')'):                         # :5503
            self.interp.error("')' expected")
        stats = image_statistics.stack_statistics(imp)            # :5504
        count.set_value(float(stats.pixel_count))                 # :5505
        if mean is not None:                                      # :5506
            mean.set_value(float(stats.mean))
        if min_ is not None:                                      # :5507
            min_.set_value(float(stats.min))
        if max_ is not None:                                      # :5508
            max_.set_value(float(stats.max))
        if std is not None:                                       # :5509
            std.set_value(float(stats.std_dev))
        if hist is not None:                                      # :5510-5518
            histogram = stats.histogram
            array = [Variable(0, float(int(histogram[i])), None)
                     for i in range(min(256, len(histogram)))]
            hist.set_array(array)

    #: `:8220-8281`'s members, the same declaration-as-data as `STACK_MEMBERS`.
    PROPERTY_MEMBERS = ("set", "get", "getNumber", "getValue", "getInfo", "setInfo",
                        "getSliceLabel", "setSliceLabel", "getDicomTag", "setList",
                        "getList")

    def do_property(self) -> Variable | None:
        """`doProperty`, `:8220-8281` — `Property.<member>`, over `ImagePlus`' **second**
        property map.

        **There are two maps and this is not the one a cell can see.** `setProp`/`getProp`
        write `imageProperties` (`ImagePlus.java:1525-1534`); `setProperty`/`getProperty`
        write `properties`; and `command_effects.js:1763`'s `img.prop` reads
        `getProperties()`, which is the second. So `command-effects.tsv:169` records
        `img.prop=none` for a click that ends by writing `CompositeProjection=Invert` into
        the first — the committed cell is blind to the whole back half of this macro, and
        `macro-reference.tsv`'s `lut` group exists because of it.

        **An empty value is a delete.** `:8235`'s `if (value.length()==0) value = null`
        meets `ImagePlus.setProp:1530-1531`'s `if (value==null) remove(key)`, so
        `Property.set(k, "")` takes the key out rather than blanking it, and a later
        `Property.get(k)` answers `""` either way. Two statements in different classes, and
        neither says so alone.
        """
        from pyfiji.ij1.interpreter import _parse_double

        self.interp.get_token()
        if self.interp.token != ord('.'):
            self.interp.error("'.' expected")
        self.interp.get_token()
        if self.interp.token not in (mc.WORD, mc.STRING_FUNCTION, mc.NUMERIC_FUNCTION,
                                     mc.ARRAY_FUNCTION):
            self.interp.error("Function name expected: ")
        name = self.interp.tokenString
        imp = self.get_image()
        if name == "set":                                         # :8231-8237
            key = self.get_first_string()
            value = self.get_last_string()
            if len(value) == 0:
                value = None
            imp.set_prop(key, value)
            return None
        if name == "get":                                         # :8238-8240
            value = imp.get_prop(self.get_string_arg())
            return Variable(0, 0.0, value if value is not None else "")
        if name in ("getNumber", "getValue"):                     # :8241-8244
            svalue = imp.get_prop(self.get_string_arg())
            return Variable(0, _parse_double(svalue) if svalue is not None
                            else float("nan"), None)
        if name == "getInfo":                                     # :8245-8249
            self.interp.get_parens()
            value = imp.get_property("Info")
            return Variable(0, 0.0, value if value is not None else "")
        if name == "setInfo":                                     # :8250-8252
            imp.set_property("Info", self.get_string_arg())
            return None
        if name == "getSliceLabel":                               # :8253-8262
            label = imp.slice_label(imp.current_slice)
            if self.interp.next_token() == ord('('):
                if self.interp.next_next_token() == ord(')'):
                    self.interp.get_parens()
                else:
                    label = imp.slice_label(java_math.cast_int(self.get_arg()))
            return Variable(0, 0.0, label if label is not None else "")
        if name == "setSliceLabel":                               # :8263-8274
            label = self.get_first_string()
            slice_ = imp.current_slice
            if self.interp.next_token() == ord(','):
                slice_ = java_math.cast_int(self.get_last_arg())
            else:
                self.interp.get_right_paren()
            if slice_ < 1 or slice_ > imp.stack_size():
                self.interp.error(f"Argument must be >=1 and <={imp.stack_size()}")
            imp.set_slice_label(label, slice_)
            from pyfiji.ij1.interpreter import Interpreter

            if not Interpreter.is_batch_mode():
                imp.repaint_window()
            return None
        if name == "getDicomTag":                                 # :8275-8277
            value = imp.get_string_property(self.get_string_arg())
            return Variable(0, 0.0, value if value is not None else "")
        if name == "setList":                                     # :8274-8276
            self._set_properties_from_string(imp)
            return None
        if name == "getList":                                     # :8277-8278
            return Variable(0, 0.0, self._properties_as_string(imp.props))
        self.interp.error("Unrecognized Property function")       # :8280
        return None

    def _set_properties_from_string(self, imp) -> None:
        """`setPropertiesFromString`, `:8284-8293` — parse `Properties` text onto `imp.props`."""
        from pyfiji.ij1 import prefs

        prop_list = self.get_string_arg()                         # :8285
        imp.props.clear()                                         # :8286
        normalized = prop_list.replace("\r\n", "\n").replace("\r", "\n")
        try:                                                      # :8287-8292
            parsed = prefs.parse_properties(normalized)
        except Exception as exc:
            self.interp.error(str(exc))
            return
        imp.props.update(parsed)

    def _properties_as_string(self, props) -> str:
        """`getPropertiesAsString`, `:8293-8308` — **sorted** `key=value\\n`, one per line.

        `Arrays.sort(keys)` is what makes the order a fact rather than a hash order, so
        `Property.getList()` on a map holding `b` then `a` answers `a=1\\nb=2\\n`.
        """
        self.interp.get_parens()
        return "".join(f"{key}={props[key]}\n" for key in sorted(props))

    def new_array(self):
        """`newArray`, `:1582-1616` — and **`newArray(5)` and `newArray(5,6)` are different
        shapes**.

        A single numeric argument is a *length*; anything else is a list of elements. So
        `newArray(3)` is three empty variables and `newArray(3,4)` is two variables holding
        3 and 4 — which is `:1606-1613`'s `array.length==1 && array[0].getString()==null`,
        tested after the whole list has been read.
        """
        if self.interp.next_token() != ord('(') or self.interp.next_next_token() == ord(')'):
            self.interp.get_parens()
            return []
        self.interp.get_left_paren()
        values = []
        while True:
            v = Variable()
            if self.is_string_arg():
                v.set_string(self.get_string())
            else:
                v.set_value(self.interp.get_expression())
            values.append(v)
            self.interp.get_token()
            if self.interp.token != ord(','):
                break
        if self.interp.token != ord(')'):
            self.interp.error("';' expected")                     # :1603, ij1's own message
        if len(values) == 1 and values[0].get_string() is None:
            size = java_math.cast_int(values[0].get_value())
            if size < 0:
                self.interp.error("Negative array size")
            return [Variable() for _ in range(size)]
        return values

    def d2s(self) -> str:
        """`:1439-1441` — `IJ.d2s(getFirstArg(), (int)getLastArg())`."""
        from pyfiji.ij1.ij import d2s

        return d2s(self.get_first_arg(), java_math.cast_int(self.get_last_arg()))

    def substring(self, s: str | None) -> str:
        """`:2764-2777` — and the end index is optional."""
        s = self._get_string_function_arg(s)
        index1 = java_math.cast_int(self.interp.get_expression())
        index2 = len(s)
        if self.interp.next_token() == ord(','):
            index2 = java_math.cast_int(self.get_last_arg())
        else:
            self.interp.get_right_paren()
        if index1 > index2:
            self.interp.error("beginIndex>endIndex")
        self.check_index(index1, 0, len(s))
        self.check_index(index2, 0, len(s))
        return s[index1:index2]

    def index_of(self, s1: str | None) -> float:
        """`:2788-2800` — with an optional `fromIndex`."""
        s1 = self._get_string_function_arg(s1)
        s2 = self.get_string()
        from_index = 0
        if self.interp.next_token() == ord(','):
            from_index = java_math.cast_int(self.get_last_arg())
            self.check_index(from_index, 0, len(s1) - 1)
        else:
            self.interp.get_right_paren()
        return float(s1.find(s2) if from_index == 0 else s1.find(s2, from_index))

    def last_index_of(self, s1: str | None) -> float:
        """`:222` (and `Interpreter.java:1755, 1985`) — delegates to `macro_builtins_str_math`."""
        from pyfiji.ij1 import macro_builtins_str_math as str_math

        return str_math.last_index_of(self, s1)

    def matches(self, s: str | None) -> float:
        """`:5660-5670` — `String.matches`, which anchors the whole string.

        Python's `re.match` anchors only the start, so this is `re.fullmatch`. Java's
        regex dialect and Python's differ in corners neither this row nor the reference
        reaches; a pattern that is valid in one and not the other errors here as it would
        there, through `:5667`'s `interp.error(""+e)`.
        """
        s = self._get_string_function_arg(s)
        regex = self.get_string()
        self.interp.get_right_paren()
        try:
            return 1.0 if re.fullmatch(regex, s) is not None else 0.0
        except re.error as e:
            self.interp.error(str(e))
            return 0.0

    def replace(self, s1: str | None) -> str:
        """`:3908-3929` — **one-character patterns are literal and longer ones are regex.**

        A rule nothing but the source states: `replace(s, ".", "-")` replaces dots, and
        `replace(s, "..", "-")` replaces every pair of characters. The length test is at
        `:3912`.
        """
        s1 = self._get_string_function_arg(s1)
        s2 = self.get_string()
        s3 = self.get_last_string()
        if len(s2) == 1:
            return "".join(s3 if c == s2[0] else c for c in s1)
        try:
            return re.sub(s2, s3, s1)
        except re.error as e:
            self.interp.error(str(e))
            return s1

    # -- #604, `macros/Search.txt`'s twelve ------------------------------------------------
    #
    # The macro's own shape is why these twelve are one slice: `Search.txt` is a search box
    # and a directory walk, so the group is the **file** built-ins plus the string arithmetic
    # a walk needs. `Display LUTs`' twelve are disjoint from it and are the drawing — the two
    # lists never shared a name, which is what let #596's slice pay three out of one and two
    # out of the other without touching either row.

    def starts_with_ends_with(self, identifier: int) -> float:
        """`startsWithEndsWith`, `:2803-2810` — two names, one body, one comparison.

        ij1's return type is `int` and the caller stores it in a `double` (`:225`), which is
        the one thing a reader should not take for a narrowing: the band is numeric and the
        language has no integers.
        """
        s1 = self.get_first_string()                              # :2804
        s2 = self.get_last_string()                               # :2805
        if identifier == mc.STARTS_WITH:                          # :2806-2807
            return 1.0 if s1.startswith(s2) else 0.0
        return 1.0 if s1.endswith(s2) else 0.0                    # :2808-2809

    def parse_int(self) -> float:
        """`parseInt`, `:3641-3661` — **and the base-10 arm does not parse an int.**

        `:3652-3653` is `n = parseDouble(s); if (!Double.isNaN(n)) n = Math.round(n)`, so
        `parseInt("3.7")` is **4** and not 3, and `parseInt("1e3")` is 1000. Only the
        explicit-radix arm (`:3655`) is `Integer.parseInt`, and that one rejects a decimal
        point. `macros/Search.txt:15-16` passes no radix and feeds it `"1"`/`"0"` out of its
        own recorded argument, where the two arms agree.

        **An out-of-range radix is silently 10** (`:3650`), not an error — so
        `parseInt("ff", 99)` reads as decimal and comes back NaN rather than complaining
        about the base.

        `Math.round` is Java's, which is floor(x+0.5) and not Python's banker's rounding:
        `round(2.5)` is 2 in Python and 3 in Java. `_jfloor(n + 0.5)` is the pair this
        module already uses for `mc.ROUND` (`:415`), reused here for the same reason.

        Both failure modes are NaN by way of `NumberFormatException` (`:3658-3660`):
        `Tools.parseDouble` already answers NaN for unparseable text, and
        `Integer.parseInt` throws. One `except` for both, as ij1 has one `catch`.
        """
        s = self.get_first_string()                               # :3642
        radix = 10                                                # :3643
        if self.interp.next_token() == ord(','):                  # :3644-3649
            self.interp.get_comma()
            radix = java_math.cast_int(self.interp.get_expression())
            if radix < 2 or radix > 36:                           # :3648
                radix = 10
        self.interp.get_right_paren()                             # :3650
        try:
            if radix == 10:                                       # :3653-3655
                n = _parse_double(s)
                if not math.isnan(n):
                    n = _jfloor(n + 0.5)                          # :3654, Math.round
            else:
                n = float(int(s, radix))                          # :3656
        except (ValueError, OverflowError):                       # :3658-3659
            n = float("nan")
        return n

    def get_string_dialog(self) -> str:
        """`getStringDialog`, `:1418-1437` — `getString(prompt, default)`, a whole dialog.

        **The title is the macro's name with `" Options"` trimmed off** (`:1425-1427`), not
        the prompt and not `"ImageJ"` — so a built-in that looks like an input box is
        actually ij1's convention for a plugin's own options dialog reached from a macro.
        `interp.macroName` is `None` for a macro run from the jar with no name set, which
        makes the title the empty string; that is ij1's answer too (`:1425`'s ternary).

        **A cancel sets `interp.done` rather than throwing** (`:1431-1432`), which is the
        quieter of the two ways this language stops: `Dialog.show`'s cancel runs `finishUp`
        and raises `MACRO_CANCELED` (`do_dialog`), and this one lets the statement finish,
        return `""`, and the interpreter notice at the top of the next one. Two cancels,
        two shapes, and `macros/Search.txt` uses the loud one.

        Unreached by any committed cell: `Search.txt:34` is `Dialog.getString()`, the
        *member*, which this port routes through `do_dialog` and not through here. It is
        built because `getString` is one of the twelve names that macro's symbols put in
        the bill, and a bill paid by building eleven and naming the twelfth would be the
        shape #596 found wrong.
        """
        from pyfiji.ij1.generic_dialog import GenericDialog

        self.interp.get_left_paren()                              # :1419
        prompt = self.get_string()                                # :1420
        self.interp.get_comma()                                   # :1421
        default_str = self.get_string()                           # :1422
        self.interp.get_right_paren()                             # :1423
        title = self.interp.macroName if self.interp.macroName is not None else ""
        if title.endswith(" Options"):                            # :1426-1427
            title = title[:-8]
        gd = GenericDialog(title)                                 # :1428
        gd.add_string_field(prompt, default_str, 20)              # :1429
        gd.show_dialog()                                          # :1430
        s = ""                                                    # :1431
        if gd.was_canceled:                                       # :1432-1433
            self.interp.done = True
        else:
            s = gd.get_next_string()                              # :1435
        return s

    def get_directory(self) -> str:
        """`getDirectory`, `:1796-1800` — `IJ.getDirectory` with the null folded to `""`.

        Four statements, and all the work is in `ij1/ij.get_directory`, which #500 built
        whole: fourteen named titles plus a chooser for anything else. The fold matters
        because `macros/Search.txt:44-63` compares the result against `""` to decide
        whether to walk a directory at all, so a `None` leaking through would be truthy
        and the macro would walk a path spelled `None`.
        """
        from pyfiji.ij1 import ij as ij_module

        d = ij_module.get_directory(self.get_string_arg())        # :1797
        if d is None:                                             # :1798
            d = ""
        return d

    def split(self):
        """`split`, `:1519-1540` — **three different splitters behind one name.**

        The delimiter string is not a delimiter *set* in every case, and which of the three
        rules applies is decided by the string's own shape:

        * a lone `","` or `";"` (`:1528-1529`) is `String.split(s2, -1)`, a **regex** with
          empty trailing fields kept — so `split("a,,b", ",")` is three elements and the
          last one can be empty;
        * a parenthesised delimiter of three characters or more (`:1530-1533`) has its
          brackets stripped and the inside used as a **regex**, which is how a macro asks
          for one explicitly;
        * anything else (`:1534-1535`) goes to `ij.util.Tools.split`, a
          `StringTokenizer` over the *characters* of the string, which produces no empty
          fields at all — and the absent second argument means whitespace.

        So `split(s, ",")` and `split(s, ",;")` are not the same kind of operation, and the
        difference is observable on consecutive delimiters. `macros/Search.txt:12` passes
        `"|"` — one character, not a comma or a semicolon, not parenthesised — so it takes
        the **third** rule and `"a||b"` gives two fields. Had it taken the first, `"|"`
        would have been a regex alternation and split every character apart.

        `:92`'s `split(s, "\\n")` also takes the third rule, where `Tools.split`'s own first
        statement forks again into `splitLines` — see `ij1/duplicator.split_lines`.

        **A `null` first argument returns `null`** (`:1526-1527`), which the language turns
        into an unassignable array. Unreachable from a macro that passes a literal or a
        string variable; transcribed because `getFirstString` can answer `None` for a
        numeric variable and the arm is two lines.

        `-1` as Java's limit keeps trailing empties; Python's `str.split` keeps them
        always, so the limit has no counterpart and the regex arm is `re.split` with no
        `maxsplit`. The one place they differ is a *zero*-limit split, which ij1 never asks
        for.
        """
        from pyfiji.ij1.duplicator import split as tools_split

        s1 = self.get_first_string()                              # :1520
        s2 = None                                                 # :1521
        if self.interp.next_token() == ord(')'):                  # :1522-1523
            self.interp.get_right_paren()
        else:
            s2 = self.get_last_string()                           # :1525
        if s1 is None:                                            # :1526-1527
            return None
        if len(s1) > 0 and s2 is not None and s2 in (",", ";"):   # :1528-1529
            strings = re.split(s2, s1)
        elif (len(s1) > 0 and s2 is not None and len(s2) >= 3     # :1530-1533
                and s2.startswith("(") and s2.endswith(")")):
            strings = re.split(s2[1:-1], s1)
        elif s2 is None or s2 == "":                              # :1534-1535
            strings = tools_split(s1, " \t\n\r")                  # Tools.java:244-246
        else:
            strings = tools_split(s1, s2)
        return [Variable(0, 0.0, t) for t in strings]             # :1536-1539

    def get_file_list(self):
        """`getFileList`, `:1542-1577` — the directory listing, **with ij1's four edits.**

        What comes back is not `File.list()`:

        1. **A directory gets a trailing `/`** (`:1560-1562`), which is how a macro tells
           the two apart with no `File.isDirectory` call — `macros/Search.txt:79`'s
           `endsWith(list[i], "/")` is the recursion test and nothing else in that macro
           asks what a name is.
        2. **Dot-files and `Thumbs.db` are dropped** (`:1555-1557`), by name, on every
           platform. So the array is shorter than the folder and a macro cannot see them.
        3. **No sort on Windows** (`:1552`) — `Arrays.sort` is guarded by `!IJ.isWindows()`,
           because NTFS hands them back in its own order and ij1 takes it. ADR 0001 pins
           Windows, so this port does not sort either, and `os.listdir` is the order the
           OS gives exactly as `File.list()` is.
        4. **A missing path, a file, or an unreadable directory is an empty array**
           (`:1544-1550`), never an error. A macro gets no way to tell "no such folder"
           from "empty folder", which is ij1's choice and is why `Search.txt` can hand it
           `dir3 = IJdir+"scripts/"` without checking that it exists.

        `File.list()` answering null (`:1549-1550`) is the unreadable-directory case;
        `os.listdir` raises there instead, so the `except OSError` is that arm.
        """
        import os

        d = self.get_string_arg()                                 # :1543
        if not os.path.isdir(d):                                  # :1545-1546
            return []
        try:
            listing = os.listdir(d)                               # :1548
        except OSError:                                           # :1549-1550
            return []
        out = []
        for name in listing:                                      # :1555-1563
            if name.startswith(".") or name == "Thumbs.db":       # :1555-1557
                continue
            if os.path.isdir(os.path.join(d, name)):              # :1560-1561
                name = name + "/"
            out.append(name)
        return [Variable(0, 0.0, n) for n in out]                 # :1573-1575

    #: `doFile`'s members this slice answers (`:4348-4439`).
    FILE_MEMBERS = (
        "open", "openAsString", "openAsRawString", "openUrlAsString", "openDialog",
        "close", "separator",
        "directory", "name", "nameWithoutExtension", "rename", "copy", "append",
        "saveString", "openSequence",
        "getLength", "length", "getNameWithoutExtension", "getName", "getDirectory",
        "getAbsolutePath", "getParent", "exists", "isDirectory", "isFile",
        "makeDirectory", "mkdir", "lastModified", "dateLastModified", "delete",
    )

    #: The two `startsWith` arms above `:4406` (`:4396`, `:4399`), both built as of B20-1
    #: (`File.setDefaultDir*`, `File.getDefaultDir*`).
    FILE_PREFIXES = ("setDefaultDir", "getDefaultDir")

    #: Empty as of B34-3 (`File.openUrlAsString` and `File.openDialog` built).
    FILE_MEMBERS_ABSENT = ()

    #: Empty as of Batch 20 (`B20-1`, which built `setDefaultDir` and `getDefaultDir`).
    FILE_PREFIXES_ABSENT = ()

    #: Empty as of Batch 15 (`B15-3`, which built `File.getName`): every arm **below**
    #: `:4406` (`new File(getStringArg())`) is now transcribed.
    FILE_MEMBERS_ABSENT2 = ()

    #: Empty, and declared rather than omitted: `:4407-4439` has **no** `startsWith` arm,
    #: and a reader comparing the two halves should find that stated. `str.startswith(())`
    #: is `False`, so the call site needs no guard.
    FILE_PREFIXES_ABSENT2 = ()

    #: Derived, so that building a member moves the number in both refusal sentences and a
    #: reader cannot find a word that outlived its tuple.
    FILE_ABSENT_COUNT = (len(FILE_MEMBERS_ABSENT) + len(FILE_PREFIXES_ABSENT)
                         + len(FILE_MEMBERS_ABSENT2) + len(FILE_PREFIXES_ABSENT2))

    def do_file(self) -> str | None:
        """`doFile`, `:4340-4441` — `File.<member>`, over thirty-two member names.

        The fourth namespace built-in in this module and the first whose members are not
        all equals-comparisons: `setDefaultDir` and `getDefaultDir` are `startsWith`
        (`:4395`, `:4398`), so `File.setDefaultDirectory` and `File.setDefaultDir` are the
        same member — `FILE_PREFIXES_ABSENT` carries them for `TABLE_PREFIXES_ABSENT`'s
        reason.

        **The dispatch is in two halves and the fold between them is a statement that
        runs.** `:4406` is `File f = new File(getStringArg())`, *below* the first sixteen
        arms and *above* the rest — so every member from `getLength` down shares one
        argument read, and a member in the first half that does not consume its parentheses
        would leave them for that line. Transcribed as two blocks for that reason rather
        than as one chain.

        **`exists` answers the string `"1"` or `"0"` and not a number** (`:4425-4426`),
        because the whole namespace is in the `STRING_FUNCTION` band; the language coerces
        it where a macro uses it as a condition, which is what `macros/Search.txt:41` does.

        Two members are built, and both are `Search.txt`'s: `exists` (`:41`) and
        `openAsString` (`:82`). The other thirty refuse by name — they want
        `java.io.File`'s mutators (`rename`, `delete`, `mkdir`, `copy`, `append`), the four
        `OpenDialog` statics, a URL reader, and `FolderOpener`. Naming rather than
        building, by this module's standing rule: a member nothing reaches and nothing
        grades is a claim about coverage.

        The counts in both refusal sentences are `len()` of the tuples above rather than
        words, so adding a member moves them.
        """
        from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

        self.interp.get_token()                                   # :4341
        if self.interp.token != ord('.'):
            self.interp.error("'.' expected")
        self.interp.get_token()                                   # :4344
        if self.interp.token not in (mc.WORD, mc.STRING_FUNCTION, mc.NUMERIC_FUNCTION,
                                     mc.PREDEFINED_FUNCTION):     # :4345-4346
            self.interp.error("Function name expected: ")
        name = self.interp.tokenString                            # :4347
        if name == "openAsString":                                # :4350-4351
            return self.open_as_string()
        if name == "openUrlAsString":                             # :4354-4355
            from pyfiji.ij1.ij import IJ

            return IJ.open_url_as_string(self.get_string_arg())
        if name == "openDialog":                                  # :4356-4357, :4473-4482
            from pyfiji.ij1.open_dialog import OpenDialog

            title = self.get_string_arg()
            od = OpenDialog(title, None)
            directory = od.get_directory()
            fname = od.get_file_name()
            return "" if fname is None else (directory + fname)
        handled, pre_result = arr_tbl.do_file_pre_fold(self, name)
        if handled:
            return pre_result
        # `:4406` — the fold. Every member below here shares this one argument read.
        path = self.get_string_arg()                              # :4406
        handled, post_result = arr_tbl.do_file_post_fold(self, name, path)
        if handled:
            return post_result
        self.interp.error(f"Unrecognized File function {name}")   # :4440
        return None

    def open_as_string(self) -> str:
        """`openAsString`, `:4538-4546` — and **it reads `IJ.openAsString`'s three answers.**

        A `null` sets `interp.done`, an `"Error: "` prefix is an `interp.error`, and
        anything else is the file. See `ij1/ij.IJ.open_as_string` for why one slot carries
        three meanings; this is the method that untangles it, and the port cannot collapse
        the pair into an exception without deleting this one.
        """
        from pyfiji.ij1.ij import IJ

        path = self.get_string_arg()                              # :4539
        s = IJ.open_as_string(path)                               # :4540
        if s is None:                                             # :4541-4542
            self.interp.done = True
        elif s.startswith("Error: "):                             # :4543-4544
            self.interp.error(s)
        return s

    def print_(self) -> None:
        """`print`, `:3663-3692` — **and three of its four arms are not printing.**

        The first argument decides what the statement is:

        * `"[Title]"` with a second argument is `printToWindow` (`:3667-3669`) — the text
          goes to the named window and not to the Log;
        * `"~0~"` is the open `PrintWriter` from `File.open` (`:3670-3680`), with its own
          `println`/`print` fork on a trailing newline;
        * otherwise the arguments are joined with **single spaces** (`:3681-3686`) and
          logged.

        So `print("[Log]", s)` and `print(s)` reach different code, and a port that only
        joined-and-logged would silently redirect the first. `"[Title]"` routes through
        `printToWindow` (`:3693-3764`) via `WindowManager.getFrame(title)` to an
        `Editor` or `TextWindow`. `macros/Search.txt:90-91`, `:99` and `:136` take the
        plain arm every time — `:136`'s `"\\\\Heading: …"` is a *Log* command and not a
        window one, and it reaches `interp.log` like any other string.

        **`interp.inPrint` is set around the whole body** (`:3664`, `:3690`) and cleared on
        the `~0~` early return as well (`:3678`) — but **not** on the `printToWindow` one
        (`:3668-3669`), which returns with the flag still set. It is read by
        `Interpreter.get_string_term` to let a bare array name print as its elements, so a
        port that dropped it would change what `print(array)` says rather than whether it
        says anything.
        """
        self.interp.inPrint = True                                # :3664
        s = self.get_first_string()                               # :3665
        if self.interp.next_token() == ord(','):                  # :3666
            if s.startswith("[") and s.endswith("]"):             # :3667-3669
                self._print_to_window(s)                          # :3668
                return                                            # :3669
            if s == "~0~":                                        # :3670-3680
                if self.writer is None:                           # :3671-3672
                    self.interp.error("File not open")
                s2 = self.get_last_string()                       # :3673
                if s2.endswith("\n"):                             # :3674-3675
                    self.writer.write(s2)
                else:                                             # :3676-3677
                    # `PrintWriter.println` ends with `line.separator`, i.e. `\r\n` on Windows.
                    self.writer.write(s2 + os.linesep)
                self.interp.inPrint = False                       # :3678
                return                                            # :3679
            parts = [s]                                           # :3681
            while True:                                           # :3682
                parts.append(self.get_next_string())              # :3684
                if self.interp.next_token() != ord(','):          # :3685
                    break
            s = " ".join(parts)                                   # :3683, :3686
        self.interp.get_right_paren()                             # :3688
        self.interp.log(s)                                        # :3689
        self.interp.inPrint = False                               # :3690

    def _print_to_window(self, s: str) -> None:
        """`Functions.printToWindow`, `:3693-3720`."""
        from pyfiji.ij1 import editor, text_window
        from pyfiji.ij1.window_manager import WindowManager

        title = s[1:-1]                                           # :3694
        s2 = self.get_last_string()                               # :3695
        is_command = s2.startswith("\\")                          # :3696
        frame = WindowManager.get_frame(title)                    # :3697
        if frame is None:                                         # :3698
            self.interp.error("Window not found")                 # :3699
        is_editor = editor.is_editor(frame)                       # :3700
        if not (is_editor or text_window.is_text_window(frame)):  # :3701
            self.interp.error("Window is not text window")        # :3702
        if is_editor:                                             # :3703
            frame.set_is_macro_window(True)                       # :3705
            if is_command:                                        # :3706
                self._handle_editor_command(frame, s2)            # :3707
            else:                                                 # :3708
                frame.append(s2)                                  # :3709
        else:                                                     # :3710
            if is_command:                                        # :3712
                self._handle_text_window_command(frame, s2)       # :3713
            else:                                                 # :3714
                frame.append(s2)                                  # :3715
                tp = frame.get_text_panel()                       # :3716
                if tp is not None:                                # :3717
                    tp.set_results_table(None)

    @staticmethod
    def _handle_editor_command(ed, s: str) -> None:
        """`Functions.handleEditorCommand`, `:3722-3731`."""
        if s.startswith("\\Update:"):                             # :3723
            ta = ed.get_text_area()                               # :3724
            text = s[8:]                                          # :3725
            if hasattr(ta, "setPlainText"):
                ta.setPlainText(text)                             # :3725
            elif hasattr(ta, "set_text"):
                ta.set_text(text)                                 # :3725
            if hasattr(ta, "setReadOnly"):
                ta.setReadOnly(True)                              # :3726
            elif hasattr(ta, "set_editable"):
                ta.set_editable(False)                            # :3726
        elif s == "\\Close":                                      # :3727
            ed.close()                                            # :3728
        else:                                                     # :3729
            ed.append(s)                                          # :3730

    def _handle_text_window_command(self, tw, s: str) -> None:
        """`Functions.handleTextWindowCommand`, `:3733-3764`."""
        from pyfiji.ij1.histogram import parse_double as tools_parse_double

        tp = tw.get_text_panel()                                  # :3734
        if s.startswith("\\Update:"):                             # :3735
            n = tp.get_line_count()                               # :3736
            s2 = s[8:]                                            # :3737
            if n == 0:                                            # :3738
                tp.append(s2)                                     # :3739
            else:                                                 # :3740
                tp.set_line(n - 1, s2)                            # :3741
            if hasattr(tw, "update_display"):
                tw.update_display()
        elif s.startswith("\\Update"):                            # :3742
            cindex = s.find(":")                                  # :3743
            if cindex == -1:                                      # :3744
                tp.append(s)                                      # :3745
                if hasattr(tw, "update_display"):
                    tw.update_display()
                return
            nstr = s[7:cindex]                                    # :3746
            parsed = tools_parse_double(nstr, -1.0)               # :3747
            line = -1 if math.isnan(parsed) else _jint(parsed)    # :3747
            if line < 0:                                          # :3748
                self.interp.error("Row index<0 or NaN")
            count = tp.get_line_count()                           # :3749
            while line >= count:                                  # :3750
                tp.append("")                                     # :3751
                count += 1                                        # :3752
            s2 = s[cindex + 1:]                                   # :3754
            tp.set_line(line, s2)                                 # :3755
            if hasattr(tw, "update_display"):
                tw.update_display()
        elif s == "\\Clear":                                      # :3756
            tp.clear()                                            # :3757
            if hasattr(tw, "update_display"):
                tw.update_display()
        elif s == "\\Close":                                      # :3758
            tw.close()                                            # :3759
        elif s.startswith("\\Headings:"):                         # :3760
            headings = s[10:]                                     # :3761
            if hasattr(tw, "set_column_headings"):
                tw.set_column_headings(headings)                  # :3761
            else:
                tp.set_column_headings(headings)                  # :3761
        else:                                                     # :3762
            tp.append(s)                                          # :3763
            if hasattr(tw, "update_display"):
                tw.update_display()

    def show_status(self) -> None:
        """`showStatus`, `:2878-2897` — and the `!` prefix is a **mode**, not a decoration.

        A message beginning with `!` suppresses every later `showStatus` from the same
        thread until something clears the flag (`IJ.java:452-462`). ij1 spells that here as
        three calls around the show: `protectStatusBar(false)`, then the show, then
        `protectStatusBar(withSign)`.

        **PyFiji has no `protectStatusBar`, and the first of those three calls is why that
        is not a gap for the built arm.** `IJ.protectStatusBar(false)` clears the flag
        immediately before the show, so on the no-`!` path ij1's flag is provably false by
        the time `IJ.showStatus` reads it and the guard at `IJ.java:462` is taken. A port
        with no flag at all takes the same branch for the same input. What it cannot
        reproduce is the `!` path, which *sets* the flag and must change what the **next**
        call does — so that arm raises in place rather than silently showing.

        `macros/Search.txt:109` and `:111` pass a plain count, so the built arm is ij1's
        statement for statement.

        **`interp.statusUpdated` (`:2896`) is written here and read nowhere in 1.54p** —
        one assignment in `Functions.java` and one declaration at `Interpreter.java:29`,
        and `grep -rn` over `build/ij1src/ImageJ-1.54p/ij/` finds nothing else. Set anyway,
        because it is a statement of the method; `interpreter.py:191` is where that is
        written down. Its neighbour `showingProgress` is the one with a reader.

        The two-argument overload (`:2881-2885`, `IJ.showStatus(s, options)`) is a named
        absence: `IJ.showStatus(String,String)` is the flashing/coloured bar and
        `ij1/ij.py` has the one-argument door alone.
        """
        from pyfiji.ij1.ij import IJ

        self.interp.get_left_paren()
        s = self.get_string()                                     # :2880
        options = None                                            # :2881
        if self.interp.next_token() == ord(','):                  # :2882-2885
            self.interp.get_comma()
            options = self.get_string()
        self.interp.get_right_paren()                             # :2886
        with_sign = s.startswith("!")                             # :2887
        if with_sign:                                             # :2888-2889
            s = s[1:]
        IJ.protect_status_bar(False)                              # :2890
        if options is not None:                                   # :2891-2892
            IJ.show_status(s, options)
        else:                                                     # :2893-2894
            IJ.show_status(s)
        IJ.protect_status_bar(with_sign)                          # :2895
        self.interp.statusUpdated = True                          # :2896

    def show_progress(self) -> None:
        """`showProgress`, `:2899-2912` — **two arities and two different fractions.**

        One argument is a fraction already (`:2908`); two are `(arg1+1.0)/arg2` (`:2906`),
        the same `+1` `IJ.showProgress(int,int)` applies and for the same reason — a
        zero-based loop index must reach 1.0 on its last pass. `macros/Search.txt:78` is
        `showProgress(i, list.length)`, the two-argument form.

        **Both ij1 arms call `progressBar.show(x, true)` and not `IJ.showProgress(x)`**,
        and the `true` is `showInBatchMode` (`ProgressBar.java:103`), which
        `IJ.showProgress` passes as `false`. So ij1 draws a macro's progress even inside
        `setBatchMode(true)` and draws a plugin's only outside it.

        **This port cannot carry that flag and says so rather than inventing a door.**
        `ij.getProgressBar()` has no counterpart here: `IJ.showProgress` records the
        fraction and notifies a listener (`ij1/ij.py:860-872`), `ui/command_thread.py:172`
        holds the `ProgressBar` state, and the seam between them passes a float. Adding a
        second parameter to `IJ.showProgress` would put a flag in a signature ij1 does not
        have one in. The two arms therefore agree with ij1 except under batch mode, where
        ij1 would draw and this records without drawing — unobservable in
        `macros/Search.txt`, which never calls `setBatchMode`, and the one thing a future
        `Display LUTs` (which calls it at `ShowAllLuts.txt:6`) would have to settle.

        `ij==null` leaves `progressBar` null and both shows are skipped (`:2900-2901`,
        `:2906`, `:2908`) — a headless macro reports no progress and still parses its
        arguments, because the parse is outside the guard. `IJ.show_progress` has no such
        guard and is always safe to call, so the arrangement is kept by calling it
        unconditionally: a headless PyFiji appends to a list nobody reads, which is the
        same observable as ij1's skip.

        `interp.showingProgress` (`:2911`) is what `finishUp:2080-2081` reads to erase the
        bar on the way out — the live twin of `statusUpdated`, which nothing reads.
        """
        from pyfiji.ij1.ij import IJ

        self.interp.get_left_paren()                              # :2902
        arg1 = self.interp.get_expression()                       # :2903
        if self.interp.next_token() == ord(','):                  # :2904-2907
            self.interp.get_comma()
            arg2 = self.interp.get_expression()
            IJ.show_progress((arg1 + 1.0) / arg2)                 # :2906
        else:
            IJ.show_progress(arg1)                                # :2908
        self.interp.get_right_paren()                             # :2909
        self.interp.showingProgress = True                        # :2911

    def get_next_string(self) -> str:
        """`getNextString`, `:493-496` — a comma and a string, for `print`'s join loop."""
        self.interp.get_comma()
        return self.get_string()

    # -- #596, `macros/MeasureStack.txt`'s ten ---------------------------------------------

    def do_run(self) -> None:
        """`doRun`, `:691-707` — **the edge from the macro language to the menu.**

        Four statements of parsing and one of running, and the parsing is the interesting
        half: `run("Measure")` and `run("Measure", "")` are different token streams and the
        same call, because `:694-700` reads the first string, looks at the next token, and
        takes a second string only if it is a comma. So `arg2` is `None` — a *missing*
        option string and not an empty one — for the one-argument form, which is the
        distinction `macro.set_options` turns into *remove the entry* rather than *store
        the empty string* (`macro.py:149-152`).

        `IJ.run(this.interp, arg1, arg2)` (`:702`) is `IJ.java:335-339`: the two-argument
        `run` wrapped in a `macroInterpreter` set and clear. **PyFiji has no
        `macroInterpreter` static, so `_run_command` below does its job after the fact.**
        In ij1 the field reroutes any `IJ.error` during the command to
        `Interpreter.abort(msg)` (`IJ.java:835-839`): no dialog, `lastErrorMessage` never
        written, and the macro stops with `Macro Error: <msg> in line N` before its next
        statement — measured on 1.54p as `canary_unknown_cmd` in
        `.scratch/gate0/m2/canaries.json`. Here the command runs, and then
        `macro.aborted()` is read: an abort with an `IJ.error` message behind it is
        `Interpreter.abort` (`Interpreter.java:2143-2151`), and an abort with none — a
        cancelled dialog — is a silent `MacroCanceled`. `IJ.last_error_message` is cleared
        before the command so an earlier message cannot be mistaken for this one, and
        cleared after an abort because ij1 never wrote it.

        `resetImage()` at `:703` is the `defaultImp`/`defaultIP` cache this class does not
        keep — named absent in the module docstring — and `:704-706`'s
        `IJ.setKeyUp(IJ.ALL_KEYS)` with `shiftKeyDown = altKeyDown = false` is the key state
        whose only writer is `setKeyDown`, which is refused. Both are absences this port can
        state rather than guess at: a field no door can make non-default cannot need
        clearing.
        """
        self.interp.get_left_paren()                             # :692
        arg1 = self.get_string()                                  # :693
        self.interp.get_token()                                   # :694
        if self.interp.token not in (ord(')'), ord(',')):         # :695-696
            self.interp.error("',' or ')'  expected")
        arg2 = None                                               # :697
        if self.interp.token == ord(','):                         # :698-701
            arg2 = self.get_string()
            self.interp.get_right_paren()
        if arg1 == "Fill":
            from pyfiji.ij1 import toolbar
            from pyfiji.ij1.window_manager import WindowManager

            imp = WindowManager.current_image
            latched = self._image_fill_state.get(imp.id) if imp is not None else None
            if latched is not None:
                # `Filler.fill:98-99` skips `setGlobalForegroundColor()` when `IJ.isMacro()
                # && ip.fillValueSet()`, filling with the value/color latched by `setColor`
                # on that image (`Functions.java:771-772, 789-790, 801-816`). Since ADR 0007
                # has no mutable `ImageProcessor` field, bind `toolbar.FOREGROUND_*` for the
                # duration of `Fill` alone and restore immediately in `finally`.
                saved_color = toolbar.FOREGROUND_COLOR
                saved_value = toolbar.FOREGROUND_VALUE
                kind, payload = latched
                try:
                    if kind == "value":
                        toolbar.FOREGROUND_VALUE = payload
                    else:
                        toolbar.FOREGROUND_COLOR = payload
                        toolbar.FOREGROUND_VALUE = float("nan")
                    self._run_command(arg1, arg2)                 # :702
                finally:
                    toolbar.FOREGROUND_COLOR = saved_color
                    toolbar.FOREGROUND_VALUE = saved_value
                return
        self._run_command(arg1, arg2)                             # :702

    def _run_command(self, arg1, arg2) -> None:
        """`IJ.run(this.interp, arg1, arg2)`, `IJ.java:335-339` — `do_run`'s docstring says
        why the `macroInterpreter` reroute is read off `macro.aborted()` afterwards."""
        from pyfiji.ij1 import executer, macro
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import MacroCanceled

        prev_err = IJ.last_error_message
        IJ.last_error_message = None
        executer.run_with_options(arg1, arg2)       # resets the abort flag on entry
        if not macro.aborted():
            if IJ.last_error_message is None:
                IJ.last_error_message = prev_err
            return
        err_msg = IJ.last_error_message
        IJ.last_error_message = None
        macro.reset_abort()
        if not err_msg:
            raise MacroCanceled()
        interp = self.interp                        # `Interpreter.abort`, `:2143-2151`
        interp.errorMessage = err_msg
        if interp.ignoreErrors:
            interp.done = True
            interp.finish_up()
        else:
            interp.error(err_msg)

    def exit(self) -> None:
        """`exit`, `:2864-2876` — **the only built-in whose job is to stop the macro.**

        The optional message is parsed by peeking: `exit` with no parentheses at all is
        legal (`macros/MeasureStack.txt:25` is `exit;`), `exit()` is legal, and
        `exit("why")` shows a message box titled `Macro`. `:2871` runs `finishUp` *before*
        the message, so the teardown happens whether or not anyone is there to read it.

        The throw is `RuntimeException(Macro.MACRO_CANCELED)` and `Macro_Runner.runMacro`
        catches it **by message** (`Macro_Runner.java:172-175`), which is the same arm
        `Interpreter.error` lands in. This port catches it by *type* instead, which is why
        `MacroError` is a subclass of `MacroCanceled` rather than its sibling: **three
        raises, one `except`**, exactly as ij1 has three throws and one `catch` — this one,
        `Interpreter.error:1402`, and `doDialog`'s cancelled `Dialog.show()`.
        """
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import MacroCanceled

        msg = None                                                # :2865
        if self.interp.next_token() == ord('('):                  # :2866-2871
            self.interp.get_left_paren()
            if self.interp.next_token() != ord(')'):
                msg = self.get_string()
            self.interp.get_right_paren()
        self.interp.finish_up()                                   # :2872
        if msg is not None:                                       # :2873-2874
            IJ.show_message("Macro", msg)
        raise MacroCanceled()                                     # :2875

    def get_voxel_size(self) -> None:
        """`getVoxelSize`, `:1907-1918` — four out-parameters off the calibration.

        `cal.getUnits()` and not `cal.getUnit()`: the plural is the *volume* unit and is
        what `macros/MeasureStack.txt:17` compares against `"pixels"`, so an uncalibrated
        image takes the branch that skips the `Table` block. The two spellings differ in
        exactly that case — `getUnit()` answers `"pixel"` where `getUnits()` answers
        `"pixels"` — and the macro would run its depth column on every plain stack if this
        read the singular.
        """
        width = self.get_first_variable()                         # :1908
        height = self.get_next_variable()                         # :1909
        depth = self.get_next_variable()                          # :1910
        unit = self.get_last_variable()                           # :1911
        imp = self.get_image()                                    # :1912
        # `imp.getCalibration()` is an attribute read here — `ImagePlus.set_calibration`'s
        # own docstring says every caller in this port reads `self.calibration` directly.
        cal = imp.calibration                                     # :1913
        width.set_value(cal.pixel_width)                          # :1914
        height.set_value(cal.pixel_height)                        # :1915
        depth.set_value(cal.pixel_depth)                          # :1916
        unit.set_string(cal.get_units())                          # :1917

    def get_stack_size(self) -> float:
        """`getStackSize`, the body of `case NSLICES` at `:214`.

        One statement, and it is `getImage().getStackSize()` rather than
        `getImage().getNSlices()`: `nSlices` in the macro language is the number of
        *planes*, so a hyperstack answers c×z×t and not z. `macros/MeasureStack.txt:13`
        loops over it only on the non-hyperstack arm, where the two agree.
        """
        self.interp.get_parens()
        return float(self.get_image().stack_size())

    def set_slice(self) -> None:
        """`setSlice`, `:3541-3555`.

        **The one-slice image is a no-op and not an error** (`:3545-3546`): `setSlice(1)` on
        a single image returns before the range test, so a macro written for a stack does
        not die on a flat one. Below that the range test is inclusive on both ends and the
        message names the stack size, so the error a macro sees tells it what it had.

        `imp.setPosition(n)` for a hyperstack and `imp.setSlice(n)` otherwise (`:3549-3552`)
        — the first takes a *stack index* and resolves it to (c,z,t), the second moves the
        displayed slice. `resetImage()` at `:3554` is the absent cache; see `do_run`.
        """
        n = java_math.cast_int(self.get_arg())                    # :3542
        imp = self.get_image()                                    # :3543
        n_slices = imp.stack_size()                               # :3544
        if n == 1 and n_slices == 1:                              # :3545-3546
            return
        if n < 1 or n > n_slices:                                 # :3547-3548
            self.interp.error(f"Argument must be >=1 and <={n_slices}")
        elif imp.is_hyperstack():                                 # :3550-3551
            imp.set_position(n)
        else:                                                     # :3552
            imp.set_slice(n)

    #: All thirty-four statics of `saveSettings`/`restoreSettings` (`:2914-2988`) are now
    #: backed either by `prefs`/`analyzer`/module globals or by `_SESSION_SETTINGS`.
    SETTINGS_ABSENT = ()

    def _settings_pairs(self):
        """All saved/restored fields (`:2914-2988`), as `(field, read, write)`."""
        from pyfiji.ij1 import (
            analyzer,
            color_processor,
            file_saver,
            ij as ij_mod,
            image_converter,
            line,
            options,
            plot_window,
            prefs,
            roi,
            toolbar,
        )

        def _get_opt_bit(b):
            return prefs.bit(b)

        def _set_opt_bit(b, v):
            word = prefs.get(prefs.OPTIONS)
            if v:
                word |= b.mask
            else:
                word &= ~b.mask
            prefs.set(prefs.OPTIONS, word)

        return (
            # field                 read                          write
            ("hideProcessStackDialog", lambda: ij_mod.hide_process_stack_dialog,
             lambda v: setattr(ij_mod, "hide_process_stack_dialog", bool(v))),  # :2917, :2956
            ("jpegQuality", file_saver.get_jpeg_quality,           # :2918
             file_saver.set_jpeg_quality),                         # :2957
            ("saveLineWidth", line.get_width, line.set_width),     # :2919, :2958
            ("doScaling", image_converter.get_do_scaling,          # :2920
             image_converter.set_do_scaling),                      # :2959
            ("usePointerCursor", lambda: bool(_SESSION_SETTINGS["usePointerCursor"]),
             lambda v: _SESSION_SETTINGS.__setitem__("usePointerCursor", bool(v))),
            ("divideByZeroValue", lambda: float(_SESSION_SETTINGS["divideByZeroValue"]),
             lambda v: _SESSION_SETTINGS.__setitem__("divideByZeroValue", float(v))),
            ("weightedColor", lambda: bool(prefs.get(prefs.WEIGHTED_COLOR)),  # :2922
             lambda v: prefs.set(prefs.WEIGHTED_COLOR, bool(v))),  # :2961-2964
            ("weights", color_processor.weighting_factors,         # :2923
             lambda w: color_processor.set_weighting_factors(*w)),  # :2976
            ("interpolateScaledImages",
             lambda: bool(_SESSION_SETTINGS["interpolateScaledImages"]),
             lambda v: _SESSION_SETTINGS.__setitem__("interpolateScaledImages", bool(v))),
            ("open100Percent", lambda: _get_opt_bit(prefs.ONE_HUNDRED_PERCENT_BIT),  # :2925
             lambda v: _set_opt_bit(prefs.ONE_HUNDRED_PERCENT_BIT, v)),  # :2966
            ("blackCanvas", lambda: _get_opt_bit(prefs.BLACK_CANVAS_BIT),  # :2926
             lambda v: _set_opt_bit(prefs.BLACK_CANVAS_BIT, v)),   # :2967
            ("useJFileChooser", lambda: _get_opt_bit(prefs.JFILE_CHOOSER_BIT),  # :2927
             lambda v: _set_opt_bit(prefs.JFILE_CHOOSER_BIT, v)),  # :2968
            ("debugMode", lambda: options.debug_mode,              # :2928
             lambda v: setattr(options, "debug_mode", bool(v))),   # :2970
            ("foregroundColor", toolbar.get_foreground_color,      # :2929
             toolbar.set_foreground_color),                        # :2971
            ("backgroundColor", toolbar.get_background_color,      # :2930
             toolbar.set_background_color),                        # :2972
            ("roiColor", roi.get_color, roi.set_color),            # :2931, :2973
            ("pointAutoMeasure", lambda: prefs.point_auto_measure,  # :2932
             lambda v: setattr(prefs, "point_auto_measure", bool(v))),
            ("requireControlKey", lambda: bool(_SESSION_SETTINGS["requireControlKey"]),
             lambda v: _SESSION_SETTINGS.__setitem__("requireControlKey", bool(v))),  # :2933
            ("useInvertingLut", lambda: _get_opt_bit(prefs.USE_INVERTING_LUT_BIT),  # :2934
             lambda v: _set_opt_bit(prefs.USE_INVERTING_LUT_BIT, v)),  # :2969
            ("subPixelResolution", lambda: bool(_SESSION_SETTINGS["subPixelResolution"]),
             lambda v: _SESSION_SETTINGS.__setitem__("subPixelResolution", bool(v))),
            ("measurements", analyzer.get_measurements,            # :2936
             analyzer.set_measurements),                           # :2974
            ("decimalPlaces", analyzer.get_precision,              # :2937
             analyzer.set_precision),                              # :2975
            ("blackBackground", prefs.black_background,            # :2938
             prefs.set_black_background),                          # :2977
            ("autoContrast", lambda: bool(prefs.get(prefs.AUTO_CONTRAST)),  # :2939
             lambda v: prefs.set(prefs.AUTO_CONTRAST, bool(v))),   # :2978
            ("pasteMode", roi.get_current_paste_mode,              # :2940
             roi.set_paste_mode),                                  # :2979
            ("plotWidth", lambda: plot_window.plot_width,          # :2941
             lambda v: setattr(plot_window, "plot_width", v)),     # :2980
            ("plotHeight", lambda: plot_window.plot_height,        # :2942
             lambda v: setattr(plot_window, "plot_height", v)),    # :2981
            ("plotFontSize", plot_window.get_default_font_size,    # :2943
             plot_window.set_default_font_size),                   # :2982
            ("plotInterpolate", lambda: plot_window.interpolate,   # :2944
             lambda v: setattr(plot_window, "interpolate", v)),    # :2983
            ("plotNoGridLines", lambda: plot_window.no_grid_lines,     # :2945
             lambda v: setattr(plot_window, "no_grid_lines", v)),      # :2984
            ("plotNoTicks", lambda: plot_window.no_ticks,          # :2946
             lambda v: setattr(plot_window, "no_ticks", v)),       # :2985
            ("profileVerticalProfile", lambda: prefs.vertical_profile,    # :2947
             lambda v: setattr(prefs, "vertical_profile", v)),            # :2986
        )

    def save_settings(self) -> None:
        """`saveSettings`, `:2914-2949`.

        **The fields are `Functions` instance fields in ij1 and they are here too**, which
        is what makes `saveSettings` a *per-macro* save rather than a global one: two macros
        running one after another each get their own, and a macro that calls `saveSettings`
        twice keeps the second. `saveSettingsCalled` (`:2947`) is the flag `restoreSettings`
        tests, and it is the whole error contract of the pair.
        """
        self.interp.get_parens()                                  # :2915
        self._settings = {field: read() for field, read, _ in self._settings_pairs()}
        self.saveSettingsCalled = True                            # :2947

    def restore_settings(self) -> None:
        """`restoreSettings`, `:2951-2988`.

        `:2953-2954` is the error and it is checked **first**, so a macro that restores
        without saving stops rather than putting back a default nobody chose.
        """
        self.interp.get_parens()                                  # :2952
        if not self.saveSettingsCalled:                           # :2953-2954
            self.interp.error("saveSettings() not called")
        for field, _, write in self._settings_pairs():
            write(self._settings[field])

    #: All forty-one arms of `setOption` (`:4715-4803`) are wired.
    OPTIONS_ABSENT = ()

    def set_option(self) -> None:
        """`setOption`, `:4704-4804` — all forty-one arms built."""
        from pyfiji.ij1 import (
            analyzer,
            calibration,
            image_converter,
            image_processor,
            measurements,
            options,
            plot_window,
            prefs,
        )
        from pyfiji.ij1.interpreter import _to_lower_us

        arg1 = self.get_first_string()                            # :4705
        state = True                                              # :4706
        if self.interp.next_token() == ord(','):                  # :4707-4712
            self.interp.get_comma()
            arg2 = self.interp.get_boolean_expression()
            self.interp.check_boolean(arg2)
            state = arg2 != 0
        self.interp.get_right_paren()                             # :4713
        arg1 = _to_lower_us(arg1)                                 # :4714
        if arg1 == "disablepopupmenu":                            # :4715-4717
            _SESSION_OPTIONS["disablepopupmenu"] = state
        elif arg1.startswith("show all"):                         # :4718-4721
            from pyfiji.ij1 import roi_manager as rm_module

            rm = (self.roiManager if self.roiManager is not None  # :4719
                  else rm_module.get_instance())
            if rm is not None:                                    # :4720
                rm.run_command("show all" if state else "show none")  # :4721
        elif arg1 == "changes":                                   # :4722-4723
            self.get_image().changes = state
        elif arg1 == "debugmode":                                 # :4724-4725
            options.debug_mode = state
        elif arg1 == "openusingplugins":                          # :4726-4727
            _SESSION_OPTIONS["openusingplugins"] = state
        elif arg1 == "queuemacros":                               # :4728-4729
            _SESSION_OPTIONS["queuemacros"] = state
        elif arg1 == "disableundo":                               # :4730-4731
            prefs.disable_undo = state
        elif arg1.startswith("openashyper"):                      # :4732-4733
            # `:4733` is `setOpenAsHyperStack(true)` and ignores `state` — ij1's, kept. The
            # field is an attribute here (`image_plus.py:963-969`) and not a setter.
            self.get_image().open_as_hyperstack = True
        elif arg1.startswith("black"):                            # :4734-4735
            prefs.set_black_background(state)
        elif arg1.startswith("display lab"):                      # :4736-4737
            analyzer.set_measurement(measurements.LABELS, state)
        elif arg1.startswith("limit to"):                         # :4738-4739
            analyzer.set_measurement(measurements.LIMIT, state)
        elif arg1.startswith("add to"):                           # :4740-4741
            analyzer.set_measurement(measurements.ADD_TO_OVERLAY, state)
        elif arg1 == "area":                                      # :4742-4743
            analyzer.set_measurement(measurements.AREA, state)
        elif arg1 == "mean":                                      # :4744-4745
            analyzer.set_measurement(measurements.MEAN, state)
        elif arg1.startswith("perim"):                            # :4746-4747
            analyzer.set_measurement(measurements.PERIMETER, state)
        elif arg1 == "stack position":                            # :4748-4749
            analyzer.set_measurement(measurements.STACK_POSITION, state)
        elif arg1.startswith("std"):                              # :4750-4751
            analyzer.set_measurement(measurements.STD_DEV, state)
        elif arg1 == "showrowindexes":                            # :4752-4753
            analyzer.get_results_table().show_row_indexes(state)
        elif arg1.startswith("show"):                             # :4754-4755
            # Below `showrowindexes` and `show all`, which are prefixes of each other.
            analyzer.set_option(arg1, state)                      # :4755
        elif arg1.startswith("bicubic"):                          # :4756-4757
            image_processor.use_bicubic = state
        elif arg1.startswith("wand") or "points" in arg1:         # :4758-4759
            from pyfiji.ij1 import wand

            wand.set_all_points(state)
        elif arg1.startswith("expandablearrays"):                 # :4760-4761
            self.expandableArrays = state
        elif arg1.startswith("loop"):                             # :4762-4763
            calibration.set_loop_back_and_forth(state)
        elif arg1.startswith("jfilechooser"):                     # :4764-4765
            word = prefs.get(prefs.OPTIONS)
            if state:
                word |= prefs.JFILE_CHOOSER_BIT.mask
            else:
                word &= ~prefs.JFILE_CHOOSER_BIT.mask
            prefs.set(prefs.OPTIONS, word)
        elif arg1.startswith("auto"):                             # :4766-4767
            prefs.set(prefs.AUTO_CONTRAST, state)
        elif arg1 == "antialiasedtext":                           # :4768-4769
            from pyfiji.ij1 import text_roi

            text_roi.set_antialiased_text(state)
        elif arg1 == "savebatchoutput":                           # :4770-4771
            from pyfiji.ij1.batch_processor import BatchProcessor

            BatchProcessor.save_output_option(state)
        elif arg1.startswith("converttomicrons"):                 # :4772-4773
            prefs.convert_to_microns = state
        elif arg1.startswith("supportmacroundo"):                 # :4774-4775
            _SESSION_OPTIONS["supportmacroundo"] = state
        elif arg1 == "inverty":                                   # :4776-4777
            imp = self.get_image()
            if imp.calibration is None:
                from pyfiji.ij1 import image_plus
                imp.calibration = calibration.Calibration(
                    bit_depth=image_plus.BIT_DEPTH[imp.image_type])
            imp.calibration.set_invert_y(state)
        elif arg1 == "scaleconversions":                          # :4778-4780
            image_converter.set_do_scaling(state)
            prefs.set(prefs.CALIBRATE_CONVERSIONS, False)
        elif arg1.startswith("copyhead"):                         # :4781-4782
            word = prefs.get(prefs.OPTIONS)
            if state:
                word |= options.COPY_HEADERS_MASK
            else:
                word &= ~options.COPY_HEADERS_MASK
            prefs.set(prefs.OPTIONS, word)
        elif arg1 == "waitforcompletion":                         # :4783-4784
            self.waitForCompletion = state
        elif arg1 == "interpolatelines":                          # :4785-4786
            plot_window.interpolate = state
        elif arg1 == "flipfitsimages":                            # :4787-4788
            from pyfiji.ij1.fits_reader import FITS_Reader

            FITS_Reader.set_flip_images(state)
        elif arg1.startswith("monospaced"):                       # :4789-4790
            _SESSION_OPTIONS["monospaced"] = state
        elif arg1.startswith("fullrange"):                        # :4791-4792
            prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, state)
        elif arg1.startswith("opengrayscale"):                    # :4793-4794
            prefs.set(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB, state)
        elif arg1.startswith("calibrate"):                        # :4795-4797
            prefs.set(prefs.CALIBRATE_CONVERSIONS, state)
            image_converter.set_do_scaling(True)
        elif arg1.startswith("mousewheel"):                       # :4798-4799
            _SESSION_OPTIONS["mousewheel"] = state
        elif arg1.startswith("setijmenubar"):                     # :4800-4801
            options.set_ij_menu_bar = state
            _SESSION_OPTIONS["setijmenubar"] = state
        else:                                                     # :4802-4803
            self.interp.error("Invalid option")

    #: `doDialog`'s members this slice answers (`:4007-4175`), in ij1's own order.
    DIALOG_MEMBERS = (
        "create", "createNonBlocking", "addString", "addDirectory", "addImageChoice", "addFile",
        "addNumber", "addSlider", "addCheckbox", "addCheckboxGroup",
        "addRadioButtonGroup", "addMessage", "addHelp", "addChoice",
        "setInsets", "addImage", "addToSameRow", "enableYesNoCancel", "setLocation",
        "getLocation", "show", "getString", "getNumber", "getCheckbox",
        "getChoice", "getImageChoice", "getRadioButton", "getYesNoCancel",
    )

    DIALOG_MEMBERS_ABSENT = ()

    def do_dialog(self) -> str | None:
        """`doDialog`, `:3998-4181` — `Dialog.<member>`, over one `GenericDialog`.

        **`gd` is one field and not a stack**, so `Dialog.create` twice drops the first
        dialog; and `:4014-4017`'s guard is what every member below `create` passes
        through, which is why the error for a forgotten `Dialog.create()` names the call
        rather than a null.

        **`show` is the only member that can end the macro** (`:4141-4147`): a cancelled
        dialog runs `finishUp` and throws `MACRO_CANCELED`, the same pair `exit` throws, so
        a macro behind a dialog stops where the user said stop rather than running on with
        default answers.

        `:4177-4179`'s `catch (IndexOutOfBoundsException)` turns a `getCheckbox()` past the
        end of the checkboxes into `"Dialog error"`. Transcribed: this port's
        `GenericDialog.get_next_boolean` raises `IndexError` in exactly that case.
        """
        from pyfiji.ij1.generic_dialog import GenericDialog

        self.interp.get_token()                                   # :3999
        if self.interp.token != ord('.'):
            self.interp.error("'.' expected")
        self.interp.get_token()                                   # :4002
        if self.interp.token not in (mc.WORD, mc.STRING_FUNCTION, mc.NUMERIC_FUNCTION,
                                     mc.PREDEFINED_FUNCTION):     # :4003-4004
            self.interp.error("Function name expected: ")
        name = self.interp.tokenString                            # :4005
        try:
            if name == "create":                                  # :4007-4009
                self.gd = GenericDialog(self.get_string_arg())
                self._gd_window_ids = None
                self._gd_window_titles = None
                return None
            if name == "createNonBlocking":                       # :4010-4012
                from pyfiji.ij1.non_blocking_generic_dialog import NonBlockingGenericDialog

                self.gd = NonBlockingGenericDialog(self.get_string_arg())
                self._gd_window_ids = None
                self._gd_window_titles = None
                return None
            if self.gd is None:                                   # :4014-4016
                self.interp.error("No dialog created with Dialog.create()")
                return None
            if name == "addString":                               # :4018-4025
                label = self.get_first_string()
                default_str = self.get_next_string()
                columns = 8                                       # :4020
                if self.interp.next_token() == ord(','):          # :4021-4022
                    columns = java_math.cast_int(self.get_next_arg())
                self.interp.get_right_paren()
                self.gd.add_string_field(label, default_str, columns)
            elif name == "addDirectory":                          # :4026-4036
                columns = 0
                label = self.get_first_string()
                default_dir = self.get_next_string()
                if self.interp.next_token() == ord(','):
                    columns = java_math.cast_int(self.get_next_arg())
                self.interp.get_right_paren()
                if columns == 0:
                    self.gd.add_directory_field(label, default_dir)
                else:
                    self.gd.add_directory_field(label, default_dir, columns)
            elif name == "addImageChoice":                        # :4037-4046
                from pyfiji.ij1.window_manager import WindowManager

                label = self.get_first_string()
                default_image = None
                if self.interp.next_token() == ord(','):
                    default_image = self.get_last_string()
                else:
                    self.interp.get_right_paren()
                if WindowManager.get_image_count() == 0:
                    self.interp.error("No images")
                if self._gd_window_titles is None:
                    ids = WindowManager.get_id_list()
                    if ids is None:
                        ids = []
                    self._gd_window_ids = list(ids)
                    titles = []
                    for img_id in self._gd_window_ids:
                        img = WindowManager.get_image(img_id)
                        titles.append("" if img is None else img.title)
                    self._gd_window_titles = titles
                self.gd.add_choice(label, self._gd_window_titles, default_image)
            elif name == "addFile":                               # :4047-4057
                columns = 0
                label = self.get_first_string()
                default_path = self.get_next_string()
                if self.interp.next_token() == ord(','):
                    columns = java_math.cast_int(self.get_next_arg())
                self.interp.get_right_paren()
                if columns == 0:
                    self.gd.add_file_field(label, default_path)
                else:
                    self.gd.add_file_field(label, default_path, columns)
            elif name == "addNumber":                             # :4058-4070
                columns = 6
                units = None
                prompt = self.get_first_string()
                default_number = self.get_next_arg()
                decimal_places = (
                    0 if java_math.cast_int(default_number) == default_number else 3
                )
                if self.interp.next_token() == ord(','):
                    decimal_places = java_math.cast_int(self.get_next_arg())
                    columns = java_math.cast_int(self.get_next_arg())
                    units = self.get_last_string()
                else:
                    self.interp.get_right_paren()
                self.gd.add_numeric_field(
                    prompt, default_number, decimal_places, columns, units
                )
            elif name == "addSlider":                             # :4071-4085
                label = self.get_first_string()
                min_value = self.get_next_arg()
                max_value = self.get_next_arg()
                default_value = self.get_next_arg()
                step_size = 0.0
                if self.interp.next_token() == ord(','):
                    self.interp.get_comma()
                    step_size = self.interp.get_expression()
                self.interp.get_right_paren()
                if step_size == 0.0:
                    self.gd.add_slider(label, min_value, max_value, default_value)
                else:
                    self.gd.add_slider(
                        label, min_value, max_value, default_value, step_size
                    )
            elif name == "addCheckbox":                           # :4086-4087
                self.gd.add_checkbox(self.get_first_string(), self.get_last_arg() == 1)
            elif name == "addCheckboxGroup":                      # :4088-4089
                self.add_checkbox_group(self.gd)
            elif name == "addRadioButtonGroup":                   # :4090-4091
                self.add_radio_button_group(self.gd)
            elif name == "addMessage":                            # :4092-4107
                msg = self.get_first_string()                     # :4093
                font = None                                       # :4094
                color = None                                      # :4095
                if self.interp.next_token() == ord(','):          # :4096
                    from pyfiji.ij1 import colors

                    self.interp.get_comma()                       # :4097
                    font_size = _jint(self.interp.get_expression())  # :4098
                    if self.interp.next_token() == ord(','):      # :4099
                        self.interp.get_comma()                   # :4100
                        color_name = self.interp.get_string()     # :4101
                        color = colors.decode(color_name, colors.BLACK)  # :4102
                    font = ("SansSerif", font_size)               # :4104
                self.interp.get_right_paren()                     # :4106
                self.gd.add_message(msg, font, color)             # :4107
            elif name == "addHelp":                               # :4108-4109
                self.gd.add_help(self.get_string_arg())
            elif name == "addChoice":                             # :4110-4121
                prompt = self.get_first_string()
                self.interp.get_comma()
                choices = self.get_string_array()
                if self.interp.next_token() == ord(','):
                    self.interp.get_comma()
                    default_choice = self.get_string()
                else:
                    default_choice = choices[0]
                self.interp.get_right_paren()
                self.gd.add_choice(prompt, choices, default_choice)
            elif name == "setInsets":                             # :4122-4123
                self.gd.set_insets(java_math.cast_int(self.get_first_arg()),
                                   java_math.cast_int(self.get_next_arg()),
                                   java_math.cast_int(self.get_last_arg()))
            elif name == "addImage":                              # :4124-4125
                from pyfiji.ij1.ij import IJ

                self.gd.add_image(IJ.open_image(self.get_string_arg()))
            elif name == "addToSameRow":                          # :4126-4128
                self.interp.get_parens()
                self.gd.add_to_same_row()
            elif name == "enableYesNoCancel":                     # :4129-4130
                self.gd.enable_yes_no_cancel(
                    self.get_first_string(), self.get_last_string()
                )
            elif name == "setLocation":                           # :4131-4132
                self.gd.set_location(
                    java_math.cast_int(self.get_first_arg()),
                    java_math.cast_int(self.get_last_arg()),
                )
            elif name == "getLocation":                           # :4133-4140
                v1 = self.get_first_variable()
                v2 = self.get_last_variable()
                loc = self.gd.location
                x, y = loc if loc is not None else (0, 0)
                v1.set_value(float(x))
                v2.set_value(float(y))
            elif name == "show":                                  # :4141-4147
                from pyfiji.ij1.interpreter import MacroCanceled

                self.interp.get_parens()
                self.gd.show_dialog()
                # A **property** and not a method here: `generic_dialog.was_canceled`
                # collapses ij1's same-named field and method onto one name, and the read is
                # the one that aborts — so `()` would answer a bool and ask nothing.
                if self.gd.was_canceled:
                    self.interp.finish_up()
                    raise MacroCanceled()
            elif name == "getString":                             # :4148-4150
                self.interp.get_parens()
                return self.gd.get_next_string()
            elif name == "getNumber":                             # :4151-4153
                self.interp.get_parens()
                return java_math.double_string(self.gd.get_next_number())
            elif name == "getCheckbox":                           # :4154-4156
                self.interp.get_parens()
                return "1" if self.gd.get_next_boolean() else "0"
            elif name == "getChoice":                             # :4157-4159
                self.interp.get_parens()
                return self.gd.get_next_choice()
            elif name == "getImageChoice":                        # :4160-4163
                from pyfiji.ij1.window_manager import WindowManager

                self.interp.get_parens()
                if not self._gd_window_ids:
                    if self.gd.choice and self.gd.choice_index < len(self.gd.choice):
                        self.gd.choice_index += 1
                    return ""
                idx = self.gd.get_next_choice_index()
                if idx < 0 or idx >= len(self._gd_window_ids):
                    return ""
                imp = WindowManager.get_image(self._gd_window_ids[idx])
                return imp.title if imp is not None else ""
            elif name == "getRadioButton":                        # :4164-4166
                self.interp.get_parens()
                return self.gd.get_next_radio_button()
            elif name == "getYesNoCancel":                        # :4167-4174
                self.interp.get_parens()
                result = "no"
                if self.gd.was_canceled:
                    result = "cancel"
                elif self.gd.was_oked:
                    result = "yes"
                return result
            else:
                self.interp.error(f"Unrecognized Dialog function {name}")   # :4176
        except IndexError:                                        # :4177-4178
            self.interp.error("Dialog error")
        return None

    def add_checkbox_group(self, gd) -> None:
        """`addCheckboxGroup(GenericDialog)`, `:4183-4196` — four arguments, in order."""
        rows = java_math.cast_int(self.get_first_arg())            # :4184
        columns = java_math.cast_int(self.get_next_arg())         # :4185
        self.interp.get_comma()                                   # :4186
        labels = self.get_string_array()                          # :4187
        n = len(labels)                                           # :4188
        dstates = self.get_last_array()                           # :4189
        if n != len(dstates):                                     # :4190-4191
            self.interp.error("labels.length!=states.length")
        states = [v == 1.0 for v in dstates]                      # :4192-4194
        gd.add_checkbox_group(rows, columns, labels, states)      # :4195

    def add_radio_button_group(self, gd) -> None:
        """`addRadioButtonGroup(GenericDialog)`, `:4198-4206` — six arguments, in order.

        A method of its own in ij1 rather than an inline arm, because the argument list is
        `(String, String[], int, int, String)` and `getStringArray` has to sit between two
        scalar readers. The explicit `getComma` at `:4200` is there for the same reason the
        `addChoice` arm has one: `getStringArray` reads an array *term* and not an
        argument, so the comma in front of it is nobody else's.
        """
        label = self.get_first_string()                           # :4199
        self.interp.get_comma()                                   # :4200
        items = self.get_string_array()                           # :4201
        rows = java_math.cast_int(self.get_next_arg())            # :4202
        columns = java_math.cast_int(self.get_next_arg())         # :4203
        default_item = self.get_last_string()                     # :4204
        gd.add_radio_button_group(label, items, rows, columns, default_item)   # :4205

    #: `doTable`'s members this slice answers (`:7232`, `:7262`, `:7264`, `:7248`,
    #: `:7274`).
    #:
    #: **`sort` joined them at [#647](https://github.com/aseeber/PyFiji/issues/647)**, which
    #: built `ResultsTable.sort(String)` for `Benchmark.run:90` and found this the only other
    #: caller in ij1's tree whose every statement this port already had. `TextPanel.sort`
    #: (`TextPanel.java:1207-1230`) is the third and is not built: it wants
    #: `getOrCreateResultsTable`, which `ij1/text_panel.py`'s header names absent.
    TABLE_MEMBERS = (
        "create", "size", "get", "getColumn", "columnExists", "getString",
        "set", "setColumn", "reset", "update", "applyMacro", "deleteRows",
        "deleteColumn", "renameColumn", "save", "open", "title", "headings",
        "allHeadings", "showRowNumbers", "showRowIndexes", "saveColumnHeader",
        "sort", "hideRowNumbers", "rename", "showArray",
        "getSelectionStart", "getSelectionEnd", "setSelection",
        "setLocAndSize", "setLocationAndSize",
        "showHistogramTable", "list",
    )

    TABLE_MEMBERS_ABSENT = ()

    #: Empty as of Batch 20 (`B20-1`, which built `saveColumnHeader*` and `showArray*`).
    TABLE_PREFIXES_ABSENT = ()

    def do_table(self) -> Variable | None:
        """`doTable`, `:7222-7296` — `Table.<member>`, delegated to `macro_builtins_array_table`."""
        from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

        return arr_tbl.do_table(self)

    def _update_table(self) -> None:
        """`updateTable`, `:7401-7408` — delegated to `macro_builtins_array_table`."""
        from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

        return arr_tbl._update_table(self)

    def _sort_table(self) -> None:
        """`sortTable`, `:7551-7561` — delegated to `macro_builtins_array_table`."""
        from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

        return arr_tbl._sort_table(self)

    def get_title(self) -> str | None:
        """`getTitle`, `:7605-7613` — the optional *second* argument of a `Table` member.

        `get_title_arg` is the other one and the pair is worth reading together: that one
        peeks for a left paren and this one peeks for a comma, because this one is called
        from a member whose left paren is already eaten.
        """
        title = None                                              # :7606
        if self.interp.next_token() == ord(','):                  # :7607-7610
            self.interp.get_comma()
            title = self.get_string()
        self.interp.get_right_paren()                             # :7611
        return title                                              # :7612

    def _results_table(self, title):
        """`getResultsTable(String)`, `:7626-7635` — delegated to `macro_builtins_array_table`."""
        from pyfiji.ij1 import macro_builtins_array_table as arr_tbl

        return arr_tbl.get_results_table(self, title)

    def get_title_arg(self) -> str | None:
        """`getTitleArg`, `:7615-7624` — **an argument list that may not be there at all.**

        `Table.size` and `Table.size()` are both legal, which is why the left paren is
        *peeked* for rather than demanded. `macros/MeasureStack.txt:18` uses the first form
        and `:22`'s `Table.update` the first as well.
        """
        title = None                                              # :7616
        if self.interp.next_token() == ord('('):                  # :7617-7622
            self.interp.get_left_paren()
            if self.interp.next_token() != ord(')'):
                title = self.get_string()
            self.interp.get_right_paren()
        return title                                              # :7623

    def get_string_array(self) -> list[str]:
        """`getStringArray`, `:605-614` — an array argument read as strings.

        `a1[i].getString()` answers None for a numeric element, and `:610`'s `"" +
        a1[i].getValue()` then renders the *number* — Java's `Double.toString` and not the
        language's own four-decimal `toString`, so `newArray(1,2)` gives `["1.0", "2.0"]`
        and not `["1", "2"]`. `java_math.double_string` is that conversion;
        `Interpreter.to_string:1623` is the other one, and the two disagree on every
        integral value.
        """
        a1 = self.get_array()                                     # :606
        out = []
        for v in a1:                                              # :608-612
            s = v.get_string()
            if s is None:
                s = java_math.double_string(v.get_value())
            out.append(s)
        return out

    @staticmethod
    def is_string_function(name: str, identifier: int) -> bool:
        """`:8314-8351` — does this `VARIABLE_FUNCTION` member answer a string?

        `_STRING_MEMBERS` is the switch; the one thing the table loses is `:8331`'s
        `(name.equals("get") && type!=TABLE)`, whose second conjunct is dead — the arm is
        already inside `case PROPERTY`, so `type` cannot be `TABLE` there. Transcribed as
        a plain `"get"` with that noted rather than carried as a condition that is always
        true.
        """
        return name in _STRING_MEMBERS.get(identifier, frozenset())

    # -- the argument grammar, `:438-690` -------------------------------------------------

    def get_string(self) -> str:
        """`:438-450` — identical to `Interpreter.get_string`, and ij1 has both."""
        s = self.interp.get_string_term()
        while True:
            self.interp.get_token()
            if self.interp.token == ord('+'):
                s += self.interp.get_string_term()
            else:
                self.interp.put_token_back()
                break
        return s

    def get_arg(self) -> float:
        """`:457-462`."""
        self.interp.get_left_paren()
        arg = self.interp.get_expression()
        self.interp.get_right_paren()
        return arg

    def get_first_arg(self) -> float:
        """`:464-467`."""
        self.interp.get_left_paren()
        return self.interp.get_expression()

    def get_next_arg(self) -> float:
        """`:469-472`."""
        self.interp.get_comma()
        return self.interp.get_expression()

    def get_last_arg(self) -> float:
        """`:474-479`."""
        self.interp.get_comma()
        arg = self.interp.get_expression()
        self.interp.get_right_paren()
        return arg

    def get_string_arg(self) -> str:
        """`:481-486`."""
        self.interp.get_left_paren()
        arg = self.get_string()
        self.interp.get_right_paren()
        return arg

    def get_first_string(self) -> str:
        """`:488-491`."""
        self.interp.get_left_paren()
        return self.get_string()

    def get_last_string(self) -> str:
        """`:498-503`."""
        self.interp.get_comma()
        arg = self.get_string()
        self.interp.get_right_paren()
        return arg

    def get_variable_arg(self) -> Variable:
        """`:513-518`."""
        self.interp.get_left_paren()
        v = self.get_variable()
        self.interp.get_right_paren()
        return v

    def get_first_variable(self) -> Variable:
        """`:520-523`."""
        self.interp.get_left_paren()
        return self.get_variable()

    def get_next_variable(self) -> Variable:
        """`:525-528`."""
        self.interp.get_comma()
        return self.get_variable()

    def get_last_variable(self) -> Variable:
        """`:530-535`."""
        self.interp.get_comma()
        v = self.get_variable()
        self.interp.get_right_paren()
        return v

    def get_variable(self) -> Variable:
        """`:537-551` — the **out-parameter** grammar.

        `getDimensions(w,h,c,s,f)` does not take five expressions; it takes five *names*,
        and this is what turns each into a `Variable` the built-in can write through. A
        name the macro has never used is pushed on the spot, which is why
        `getDimensions(a1,a2,a3,a4,a5)` needs no declaration.

        `a[3]` is legal here too (`:544-548`): an array element is a `Variable`, so
        `getDimensions(d[0],d[1],d[2],d[3],d[4])` writes into one array. The index is
        bounds-checked against the array's *logical* size.
        """
        self.interp.get_token()
        if self.interp.token != mc.WORD:
            self.interp.error("Variable expected")
        v = self.interp.lookup_local_variable(self.interp.tokenAddress)
        if v is None:
            v = self.interp.push(self.interp.tokenAddress, 0.0, None)
        array = v.get_array()
        if array is not None:                                     # :544-548
            index = self.interp.get_index()
            self.check_index(index, 0, v.get_array_size() - 1)
            v = array[index]
        return v

    def get_first_array_variable(self) -> Variable:
        """`:553-556`."""
        self.interp.get_left_paren()
        return self.get_array_variable()

    def get_next_array_variable(self) -> Variable:
        """`:558-561`."""
        self.interp.get_comma()
        return self.get_array_variable()

    def get_last_array_variable(self) -> Variable:
        """`:563-568`."""
        self.interp.get_comma()
        v = self.get_array_variable()
        self.interp.get_right_paren()
        return v

    def get_array_variable(self) -> Variable:
        """`:570-578` — `get_variable` **without** the index arm.

        The difference is the whole of why ij1 has both: `getLut(r,g,b)` is going to
        *replace* each variable's array, so an `r[0]` there would be a nonsense the parser
        must not accept, and a bare `r` that has never held anything must be pushed empty
        rather than errored on.
        """
        self.interp.get_token()
        if self.interp.token != mc.WORD:
            self.interp.error("Variable expected")
        v = self.interp.lookup_local_variable(self.interp.tokenAddress)
        if v is None:
            v = self.interp.push(self.interp.tokenAddress, 0.0, None)
        return v

    def get_first_array(self) -> list[float]:
        """`:580-583`."""
        self.interp.get_left_paren()
        return self.get_numeric_array()

    def get_next_array(self) -> list[float]:
        """`:585-588`."""
        self.interp.get_comma()
        return self.get_numeric_array()

    def get_last_array(self) -> list[float]:
        """`:590-595`."""
        self.interp.get_comma()
        a = self.get_numeric_array()
        self.interp.get_right_paren()
        return a

    def get_numeric_array(self) -> list[float]:
        """`:597-603` — `getArray()` with `getValue()` over it.

        `Variable.getValue` converts a string element through `Double.valueOf`, so an array
        of numerals works and an array of words comes through as NaN rather than erroring.
        """
        return [v.get_value() for v in self.get_array()]

    def get_array(self) -> list[Variable]:
        """`:616-650` — *an array-valued argument*, which is four different things.

        A `Table` member, a `newArray(...)` written in place, any other array function, or
        a word naming a variable. The last arm **truncates to the logical size**
        (`:638-645`): an expandable array that grew its backing store answers with the
        elements it has, not with the slots.
        """

        self.interp.get_token()
        if (self.interp.token == mc.VARIABLE_FUNCTION
                and self.pgm.table[self.interp.tokenAddress].type == mc.TABLE):
            v = self.get_variable_function(mc.TABLE)              # :618-624
            if v is not None:
                arr = v.get_array()
                if arr is not None:
                    return arr
        # `:625-626` and `:627` — ij1 computes both flags and `newArray` implies the type
        # *is* `NEW_ARRAY`, so the first branch below is the second with its argument
        # spelled out. Kept as two branches because that is how the source reads and the
        # redundancy is ij1's.
        new_array = (self.interp.token == mc.ARRAY_FUNCTION
                     and self.pgm.table[self.interp.tokenAddress].type == mc.NEW_ARRAY)
        array_function = self.interp.token == mc.ARRAY_FUNCTION
        if not (self.interp.token == mc.WORD or new_array or array_function):
            self.interp.error("Array expected")
        if new_array:                                             # :630-631
            a = self.get_array_function(mc.NEW_ARRAY)
        elif array_function:                                      # :632-633
            a = self.get_array_function(self.pgm.table[self.interp.tokenAddress].type)
        else:
            v = self.interp.lookup_variable()
            a = v.get_array()
            size = v.get_array_size()
            if a is not None and len(a) != size:                  # :638-645
                a = list(a[:size])
                v.set_array(a)
                a = v.get_array()
        if a is None:                                             # :646-647
            self.interp.error("Array expected")
            a = []
        return a

    def _get_string_function_arg(self, s: str | None) -> str:
        """`:2779-2786` — *was this called as `f(s, …)` or as `s.f(…)`?*

        `None` means the function form, so the receiver is the first argument and a comma
        follows it; a string means the member form, so only a `(` has been seen. One
        method serves `substring`, `indexOf`, `matches` and `replace`, which is why each
        of those has both spellings.
        """
        if s is None:
            s = self.get_first_string()
            self.interp.get_comma()
        else:
            self.interp.get_left_paren()
        return s

    def is_string_arg(self) -> bool:
        """`:2848-2862` — look ahead one token and decide whether to parse a string."""
        from pyfiji.ij1 import variable as variable_module

        next_token = self.pgm.code[self.interp.pc + 1]
        tok = next_token & 0xFF
        if tok in (mc.STRING_CONSTANT, mc.STRING_FUNCTION):
            return True
        if tok == mc.VARIABLE_FUNCTION and self.interp.is_string(self.interp.pc + 1):
            return True
        if tok != mc.WORD:
            return False
        v = self.interp.lookup_variable_at(next_token >> mc.TOK_SHIFT)
        if v is None:
            return False
        if v.get_type() != variable_module.ARRAY:
            return v.get_type() == variable_module.STRING
        array = v.get_array()
        if len(array) == 0 or self.interp.next_next_token() == ord('.'):
            return False
        return array[0].get_type() == variable_module.STRING

    def is_array_arg(self) -> bool:
        """`isArrayArg()`, `:3153-3162`."""
        from pyfiji.ij1 import variable as variable_module

        next_token = self.pgm.code[self.interp.pc + 1]            # :3154
        tok = next_token & 0xFF                                   # :3155
        if tok == mc.ARRAY_FUNCTION:                              # :3156
            return True
        if tok != mc.WORD:                                        # :3157
            return False
        v = self.interp.lookup_variable_at(next_token >> mc.TOK_SHIFT)  # :3158
        if v is None:                                             # :3159
            return False
        return (v.get_type() == variable_module.ARRAY
                and self.interp.next_next_token() != ord('['))    # :3161

    def set_multiple_indexes(self, rm) -> float:
        """`setMultipleIndexes(RoiManager)`, `:3164-3178`."""
        if self.interp.next_token() == ord(','):                  # :3165
            self.interp.get_comma()                               # :3166
        indexes = self.get_numeric_array()                        # :3167
        self.interp.get_right_paren()                             # :3168
        selected = []                                             # :3169
        count = rm.get_count()                                    # :3170
        for idx_val in indexes:                                   # :3171
            idx = _jint(idx_val)                                  # :3172
            if idx < 0 or idx >= count:                           # :3173
                self.interp.error(f"Invalid index: {idx}")        # :3174
            selected.append(idx)
        rm.set_selected_indexes(selected)                         # :3176
        return float("nan")                                       # :3177

    def roi_manager(self) -> float:
        """`roiManager()`, `:3076-3151` — macro interface to `RoiManager`."""
        from pyfiji.ij1 import executer, roi_manager as rm_module
        from pyfiji.ij1.interpreter import Interpreter

        cmd = self.get_first_string().lower()                     # :3077-3078
        path = None                                               # :3079
        color = None                                              # :3080
        line_width = 1.0                                          # :3081
        index = 0                                                 # :3082
        dx = 0.0                                                  # :3083
        dy = 0.0                                                  # :3083
        count_or_index = float("nan")                             # :3084
        two_arg_command = cmd in (                                # :3085-3088
            "open", "save", "rename", "set color", "set fill color",
            "set line width", "associate", "centered", "usenames",
            "save selected",
        )
        select = (cmd == "select")                                # :3089
        multi_select = False                                      # :3090
        add = (cmd == "add")                                      # :3091
        if two_arg_command:                                       # :3092
            path = self.get_last_string()                         # :3093
        elif add:                                                 # :3094
            if self.interp.next_token() == ord(','):              # :3095
                self.interp.get_comma()                           # :3096
                color = self.get_string()                         # :3097
            if self.interp.next_token() == ord(','):              # :3099
                self.interp.get_comma()                           # :3100
                line_width = self.interp.get_expression()         # :3101
            self.interp.get_right_paren()                         # :3103
        elif select:                                              # :3104
            self.interp.get_comma()                               # :3105
            multi_select = self.is_array_arg()                    # :3106
            if not multi_select:                                  # :3107
                index = _jint(self.interp.get_expression())       # :3108
                self.interp.get_right_paren()                     # :3109
        elif cmd == "translate":                                  # :3111
            dx = self.get_next_arg()                              # :3112
            dy = self.get_last_arg()                              # :3113
        else:
            self.interp.get_right_paren()                         # :3115

        if rm_module.get_instance() is None and self.roiManager is None:  # :3116
            if Interpreter.is_batch_mode() or rm_module.show_listener is None:  # :3117
                # Headless / batch mode: register a windowless singleton so subsequent
                # macros and callers (e.g. RoiManager.get_roi_manager) share its ROIs.
                self.roiManager = rm_module.get_roi_manager()     # :3118
            else:
                executer.run("ROI Manager...")                    # :3120
        rm = (self.roiManager if self.roiManager is not None
              else rm_module.get_instance())                      # :3122
        if rm is None:                                            # :3123
            self.interp.error("ROI Manager not found")            # :3124
        if multi_select:                                          # :3125
            return self.set_multiple_indexes(rm)                  # :3126
        if two_arg_command:                                       # :3127
            rm.run_command(cmd, path)                             # :3128
        elif add:                                                 # :3129
            rm.run_command("Add", color, line_width)              # :3130
        elif select:                                              # :3131
            n = rm.get_count()                                    # :3132
            self.check_index(index, 0, n - 1)                     # :3133
            if self.shiftKeyDown or self.altKeyDown:              # :3134
                rm.select(index, self.shiftKeyDown, self.altKeyDown)  # :3135
                self.shiftKeyDown = self.altKeyDown = False       # :3136
            else:
                rm.select(index)                                  # :3138
        elif cmd in ("count", "size"):                            # :3139
            count_or_index = float(rm.get_count())                # :3140
        elif cmd == "index":                                      # :3141
            count_or_index = float(rm.get_selected_index())       # :3142
        elif cmd == "translate":                                  # :3143
            rm.translate(dx, dy)                                  # :3144
            return float("nan")                                   # :3145
        else:                                                     # :3146
            if not rm.run_command(cmd):                           # :3147
                self.interp.error("Invalid ROI Manager command")  # :3148
        return count_or_index                                     # :3150

    def do_string(self) -> str | None:
        """`Functions.doString()`, `:4957-5098`."""
        from pyfiji.ij1 import analyzer, macro_builtins_str_math as str_math
        from pyfiji.ij1.interpreter import _java_trim

        self.interp.get_token()                                   # :4958
        if self.interp.token != ord('.'):                         # :4959
            self.interp.error("'.' expected")                     # :4960
        self.interp.get_token()                                   # :4961
        if self.interp.token not in (mc.WORD, mc.STRING_FUNCTION):  # :4962
            self.interp.error("Function name expected: ")         # :4963
        name = self.interp.tokenString                            # :4964
        if name == "append":                                      # :4965-4966, :5051-5057
            text = self.get_string_arg()
            if self.buffer is None:
                self.buffer = []
            self.buffer.append(text)
            return None
        if name == "copy":                                        # :4967-4968, :5059-5065
            _copy_string_to_clipboard(self.get_string_arg())
            return None
        if name == "copyResults":                                 # :4969-4970, :5077-5085
            self._copy_results()
            return None
        if name == "getResultsHeadings":                          # :4971-4972, :5045-5049
            self.interp.get_parens()
            return analyzer.get_results_table().get_column_headings()
        if name == "paste":                                       # :4973-4974, :5067-5075
            self.interp.get_parens()
            return _paste_string_from_clipboard()
        if name == "resetBuffer":                                 # :4975-4976, :5087-5091
            self.interp.get_parens()
            self.buffer = []
            return None
        if name == "buffer":                                      # :4977-4978, :5093-5098
            self.interp.get_parens()
            if self.buffer is None:
                self.buffer = []
            return "".join(self.buffer)
        if name == "show":                                        # :4979-4980
            str_math.show_string(self)
            return None
        if name == "join":                                        # :4981-4982
            return str_math._string_join(self)
        if name == "trim":                                        # :4983-4984
            return _java_trim(self.get_string_arg())
        if name == "pad":                                         # :4985-4986
            return str_math._pad(self)
        if name == "format":                                      # :4987-4988, :4997-5009
            command = self.get_first_string()
            params = []
            while self.interp.next_token() == ord(','):
                params.append(self.get_next_arg())
            self.interp.get_right_paren()
            try:
                return str_math._java_format(command, params)
            except ValueError as e:
                self.interp.error(str(e))
                return None
        if name == "setFontSize":                                 # :4989-4991
            str_math.set_font_size(self)
            return None
        self.interp.error("Unrecognized String function")         # :4993
        return None

    def _copy_results(self) -> None:
        """`Functions.copyResults()`, `:5077-5085`, `TextPanel.copySelection`, `TextPanel.java:768-821`."""
        from pyfiji.ij1 import analyzer, options, prefs
        from pyfiji.ij1.ij import IJ

        self.interp.get_parens()                                  # :5078
        opt_word = prefs.get(prefs.OPTIONS)
        copy_headers = bool(opt_word & options.COPY_HEADERS_MASK)
        no_row_numbers = bool(opt_word & options.NO_ROW_NUMBERS_MASK)

        if IJ.is_results_window():                                # :5079-5083
            tp = IJ.get_text_panel()
            if tp is None or not tp.rows or tp.row_count == 0:
                return
            if tp.sel_start != -1 and tp.sel_end != -1:
                sel_start, sel_end = tp.sel_start, tp.sel_end
            else:
                sel_start, sel_end = 0, tp.row_count - 1
            rt2 = tp.rt
            has_row_numbers = rt2 is not None and rt2.show_row_numbers()
            headings = tp.labels or ""
            rows = tp.rows[sel_start:sel_end + 1]
            include_headers = (copy_headers and headings != ""
                               and sel_start == 0 and sel_end == tp.row_count - 1)
        else:
            rt = analyzer.get_results_table()
            if rt is None or rt.size() == 0 or self.resultsPending:  # :5079-5080
                self.interp.error("No results")
                return
            has_row_numbers = rt.show_row_numbers()
            headings = rt.get_column_headings()
            rows = [rt.get_row_as_string(i) for i in range(rt.size())]
            sel_start, sel_end = 0, len(rows) - 1
            include_headers = copy_headers and headings != ""

        def _strip_row_num(line: str) -> str:
            idx = line.find("\t")
            return line[idx + 1:] if idx != -1 else line

        parts: list[str] = []
        if include_headers:                                       # TextPanel.java:776-786
            hdr = _strip_row_num(headings) if (has_row_numbers and no_row_numbers) else headings
            parts.append(hdr + "\n")
        for offset, row_str in enumerate(rows):                   # TextPanel.java:787-800
            if row_str.endswith("\t"):
                row_str = row_str[:-1]
            if has_row_numbers and no_row_numbers and headings != "":
                row_str = _strip_row_num(row_str)
            parts.append(row_str)
            if (sel_start + offset) < sel_end or sel_end > sel_start:
                parts.append("\n")
        _copy_string_to_clipboard("".join(parts))

    def do_ij(self) -> str | None:
        """`Functions.doIJ()`, `:6667-6700`."""
        from pyfiji.ij1 import ij as ij_module, macro_builtins_str_math as str_math
        from pyfiji.ij1.ij import IJ

        self.interp.get_token()                                   # :6668
        if self.interp.token != ord('.'):                         # :6669
            self.interp.error("'.' expected")                     # :6670
        self.interp.get_token()                                   # :6671
        if self.interp.token not in (mc.WORD, mc.NUMERIC_FUNCTION):  # :6672
            self.interp.error("Function name expected: ")         # :6673
        name = self.interp.tokenString                            # :6674
        if name == "pad":                                         # :6675-6676
            return str_math._pad(self)
        if name == "deleteRows":                                  # :6677-6678
            str_math._ij_delete_rows(self)
            return None
        if name == "log":                                         # :6679-6680
            IJ.log(self.get_string_arg())
            return None
        if name == "freeMemory":                                  # :6681-6682
            self.interp.get_parens()
            return ij_module.free_memory()
        if name == "currentMemory":                               # :6683-6684
            self.interp.get_parens()
            return str(ij_module.current_memory())
        if name == "maxMemory":                                   # :6685-6686
            self.interp.get_parens()
            return str(ij_module.max_memory())
        if name == "getToolName":                                 # :6687-6688
            self.interp.get_parens()
            return str_math._get_tool_name()
        if name == "redirectErrorMessages":                       # :6689-6690
            str_math._ij_redirect_error_messages(self)
            return None
        if name == "renameResults":                               # :6691-6692
            str_math._ij_rename_results(self)
            return None
        if name == "getFullVersion":                              # :6693-6694
            self.interp.get_parens()
            return str(ij_module.get_full_version())
        if name == "checksum":                                    # :6695-6696
            return str_math._checksum(self)
        self.interp.error("Unrecognized IJ function name")        # :6698
        return None

    def check_index(self, index: int, lower: int, upper: int) -> None:
        """`:687-690`."""
        if index < lower or index > upper:
            self.interp.error(
                f"Index ({index}) is outside of the {lower}-{upper} range")

    def dump(self) -> None:
        """`Interpreter.dump()`, `Interpreter.java:2043-2062` & `Program.java:138-156`."""
        self.interp.get_parens()                                  # Interpreter.java:2044
        if not self.interp.done:                                  # Interpreter.java:2045
            self._dump_interpreter()

    def _dump_interpreter(self) -> None:
        """Log symbol table, tokenized program, and active stack entries via `IJ.log`."""
        from pyfiji.ij1.ij import IJ

        pgm = self.interp.pgm if self.interp.pgm is not None else self.pgm
        IJ.log("")                                                # Program.java:139
        IJ.log("Symbol Table")                                    # Program.java:140
        for i, symbol in enumerate(pgm.table):                    # Program.java:141-146
            if symbol is None:
                break
            IJ.log(f"{i} {symbol}")
        IJ.log("")                                                # Program.java:150
        IJ.log("Tokenized Program")                               # Program.java:151
        for i in range(pgm.pc + 1):                               # Program.java:154-155
            IJ.log(
                f"{i}\t {pgm.lineNumbers[i]}   "
                f"{pgm.code[i] & mc.TOK_MASK}   {pgm.decode_token(pgm.code[i])}"
            )
        IJ.log("")                                                # Interpreter.java:2053
        IJ.log("Stack")                                           # Interpreter.java:2054
        if self.interp.stack is not None:                         # Interpreter.java:2055
            for i in range(self.interp.topOfStack, -1, -1):       # Interpreter.java:2056
                v = self.interp.stack[i]                          # Interpreter.java:2057
                symbol = (
                    pgm.table[v.symTabIndex]
                    if v is not None and 0 <= v.symTabIndex < len(pgm.table)
                    else None
                )                                                 # Interpreter.java:2058
                sym_name = symbol.str if symbol is not None else "null"
                if v is None:
                    v_str = "null"
                else:
                    try:
                        v_str = str(v)
                    except (ValueError, OverflowError):
                        v_str = str(v.get_value())
                IJ.log(f"{i} {sym_name} {v_str}")                 # Interpreter.java:2059

    def get_font_list(self) -> list[Variable]:
        """`getFontList()`, `:4692-4702` — deterministic sorted cross-platform font families."""
        from pyfiji.ij1 import text

        self.interp.get_parens()                                  # :4693
        if text.available_font_families_listener is not None:
            families = sorted(
                set(_STANDARD_FONT_FAMILIES)
                | set(text.available_font_families_listener())
            )
        else:
            families = list(_STANDARD_FONT_FAMILIES)
        return [Variable(0, 0.0, name) for name in families]      # :4698-4701

    def new_menu(self) -> list[Variable]:
        """`newMenu()`, `:4837-4849` — register a menu tool definition and return its items."""
        name = self.get_first_string()                            # :4838
        self.interp.get_comma()                                   # :4839
        commands = self.get_string_array()                        # :4840
        self.interp.get_right_paren()                             # :4841
        if not name:
            self.interp.error("Menu name expected")
        items = list(commands)
        self.menus[name] = items                                  # :4842-4844
        _MENU_REGISTRY[name] = list(items)
        return [Variable(0, 0.0, cmd) for cmd in items]           # :4845-4848

    def debug(self) -> str:
        """`debug()`, `:6041-6077` — headless debugger state & dump without GUI debugger."""
        from pyfiji.ij1 import options
        from pyfiji.ij1.interpreter import _to_lower_us

        arg = "break"                                             # :6043
        if self.interp.next_token() == ord('('):                  # :6044
            if self.interp.next_next_token() == ord(')'):
                self.interp.get_parens()
            else:
                arg = _to_lower_us(self.get_string_arg())         # :6045
        else:
            self.interp.get_parens()                              # :6047
        if arg == "conditional":                                  # :6048
            if options.debug_mode:                                # :6049
                arg = "break"                                     # :6050
            else:
                return ""                                         # :6052
        if arg == "run":                                          # :6061
            self.debug_mode = 4                                   # :6062, Debugger.RUN_TO_COMPLETION
        elif arg in ("break", "step"):                            # :6063
            self.debug_mode = 1                                   # :6064, Debugger.STEP
        elif arg == "trace":                                      # :6065
            self.debug_mode = 2                                   # :6066, Debugger.TRACE
        elif "fast" in arg:                                       # :6067
            self.debug_mode = 3                                   # :6068, Debugger.FAST_TRACE
        elif arg == "dump":                                       # :6069
            self._dump_interpreter()                              # :6070
        elif arg == "abort":
            self.debug_mode = 0                                   # Debugger.NOT_DEBUGGING
            self.interp.done = True
        elif "throw" in arg:                                      # :6071
            raise ValueError("debug(\"throw\")")                  # :6072
        else:
            self.interp.error(                                    # :6074
                "Argument must be 'run', 'break', 'trace', 'fast-trace' or 'dump'"
            )
        self.interp.debugMode = self.debug_mode
        return ""                                                 # :6076

    def do_exec(self) -> str | None:
        """`Functions.exec()`, `Functions.java:5179-5234`."""
        import subprocess

        from pyfiji.ij1 import outside
        from pyfiji.ij1.ij import IJ

        arg1 = self.get_first_string()                            # :5182
        if self.interp.next_token() == ord(','):                  # :5183
            cmd = [arg1]                                          # :5185
            while True:
                cmd.append(self.get_next_string())                # :5187
                if self.interp.next_token() != ord(','):          # :5188
                    break
        else:
            cmd = arg1.split()                                    # :5192
        self.interp.get_right_paren()                             # :5193
        opening_doc = (
            (len(cmd) == 2 and cmd[0] == "open")
            or (len(cmd) == 5 and cmd[3] == "excel.exe")
        )                                                         # :5194
        if opening_doc and IJ.is_windows():                       # :5195-5207
            target = cmd[1] if len(cmd) >= 2 else ""
            if target.lower().startswith("http://"):
                cmd = ["cmd", "/c", "start", target]
            else:
                cmd = ["cmd", "/c", target]
        return_immediately = opening_doc or not self.waitForCompletion  # :5211
        self.waitForCompletion = True                             # :5212
        try:
            if return_immediately:                                # :5213
                outside.runtime_exec(
                    tuple(cmd), "Functions.java:5210", waits=False,
                )
                return None                                       # :5215
            proc = subprocess.run(cmd, capture_output=True, text=True)  # :5210
            return proc.stdout                                    # :5222, :5233
        except OSError as exc:                                    # :5228
            return f"{exc}\n"                                     # :5229

    def call(self) -> str | None:
        """`Functions.call()`, `Functions.java:4607-4689` — explicit `if/elif` static dispatch."""
        from pyfiji.ij1 import browser_launcher, ij, imagej, macro, prefs, toolbar
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import Interpreter
        from pyfiji.ij1.window_manager import WindowManager

        full_name = self.get_first_string()                       # :4609
        args: list[str] = []
        if self.interp.next_token() == ord(','):                  # :4620
            while True:
                args.append(self.get_next_string())               # :4623
                if self.interp.next_token() != ord(','):          # :4624
                    break
        self.interp.get_right_paren()                             # :4627

        dot = full_name.rfind(".")                                # :4610
        if dot < 0:                                               # :4611
            self.interp.error("'classname.methodname' expected")  # :4612
            return None                                           # :4613
        class_name = full_name[:dot]                              # :4615
        method_name = full_name[dot + 1:]                         # :4616
        n = len(args)

        def _fmt(obj) -> str | None:
            if obj is None:
                return None
            if isinstance(obj, bool):
                return "true" if obj else "false"
            return str(obj)

        if class_name == "ij.IJ":
            if method_name == "getToolName" and n == 0:
                return _fmt(IJ.get_tool_name())
            if method_name == "log" and n == 1:
                IJ.log(args[0])
                return None
            if method_name == "showStatus" and n == 1:
                IJ.show_status(args[0])
                return None
            if method_name == "showMessage" and n == 1:
                IJ.show_message(args[0])
                return None
            if method_name == "showMessage" and n == 2:
                IJ.show_message(args[0], args[1])
                return None
            if method_name == "error" and n == 1:
                IJ.error(args[0])
                return None
            if method_name == "error" and n == 2:
                IJ.error(args[0], args[1])
                return None
            if method_name in ("getDirectory", "getDir") and n == 1:
                return _fmt(ij.get_directory(args[0]))
            if method_name == "run" and n == 1:
                IJ.run(args[0])
                return None
            if method_name == "run" and n == 2:
                IJ.run(args[0], args[1])
                return None
            if method_name == "runMacro" and n == 1:
                return _fmt(IJ.run_macro(args[0]))
            if method_name == "runMacro" and n == 2:
                return _fmt(IJ.run_macro(args[0], args[1]))
            if method_name == "open" and n == 1:
                IJ.open(args[0])
                return None
            if method_name in ("getVersion", "getFullVersion") and n == 0:
                return _fmt(imagej.VERSION)
            if method_name == "escapePressed" and n == 0:
                return _fmt(IJ.escape_pressed())
            if method_name == "resetEscape" and n == 0:
                IJ.reset_escape()
                return None
            if method_name == "beep" and n == 0:
                IJ.beep()
                return None
            if method_name == "saveString" and n == 2:
                return _fmt(IJ.save_string(args[0], args[1]))
            if method_name == "openAsString" and n == 1:
                return _fmt(IJ.open_as_string(args[0]))
            if method_name == "getErrorMessage" and n == 0:
                return _fmt(IJ.get_error_message())
            if method_name == "isWindows" and n == 0:
                return "true"
            if method_name in ("isMacOSX", "isLinux") and n == 0:
                return "false"
            self.interp.error(
                f"Could not find the method {method_name} with {n} parameter(s) in class {class_name}"
            )
            return None

        if class_name == "ij.Prefs":
            if method_name == "set" and n == 2:
                prefs.set_string(args[0], args[1])
                return None
            if method_name == "get" and n == 2:
                val = prefs.get_string(args[0])
                if val is None:
                    val = prefs.get_string("." + args[0])
                return val if val is not None else args[1]
            if method_name == "getHomeDir" and n == 0:
                return _fmt(prefs.get_home_dir())
            if method_name == "getImageJDir" and n == 0:
                return _fmt(prefs.get_imagej_dir())
            if method_name == "getThreads" and n == 0:
                return _fmt(prefs.get_threads())
            self.interp.error(
                f"Could not find the method {method_name} with {n} parameter(s) in class {class_name}"
            )
            return None

        if class_name == "ij.plugin.BrowserLauncher":
            if method_name == "open" and n == 1:
                return _fmt(browser_launcher.BrowserLauncher.open(args[0]))
            if method_name == "openURL" and n == 1:
                browser_launcher.BrowserLauncher.open_url(args[0])
                return None
            self.interp.error(
                f"Could not find the method {method_name} with {n} parameter(s) in class {class_name}"
            )
            return None

        if class_name == "ij.WindowManager":
            if method_name == "getImageCount" and n == 0:
                return _fmt(WindowManager.get_image_count())
            if method_name == "getWindowCount" and n == 0:
                return _fmt(WindowManager.get_window_count())
            if method_name == "getCurrentTitle" and n == 0:
                imp = WindowManager.get_current_image()
                return imp.title if imp is not None else ""
            if method_name == "closeAllWindows" and n == 0:
                return _fmt(WindowManager.close_all_windows())
            if method_name == "getFrame" and n == 1:
                return _fmt(WindowManager.get_frame(args[0]))
            self.interp.error(
                f"Could not find the method {method_name} with {n} parameter(s) in class {class_name}"
            )
            return None

        if class_name == "ij.gui.Toolbar":
            if method_name == "getToolName" and n == 0:
                return _fmt(toolbar.get_tool_name())
            if method_name == "getToolId" and n == 0:
                return _fmt(toolbar.get_tool_id())
            if method_name == "setTool" and n == 1:
                return _fmt(toolbar.set_tool_by_name(args[0]))
            self.interp.error(
                f"Could not find the method {method_name} with {n} parameter(s) in class {class_name}"
            )
            return None

        if class_name == "ij.Macro":
            if method_name == "getOptions" and n == 0:
                return _fmt(macro.get_options())
            if method_name == "setOptions" and n == 1:
                macro.set_options(args[0])
                return None
            if method_name == "abort" and n == 0:
                macro.abort()
                return None
            self.interp.error(
                f"Could not find the method {method_name} with {n} parameter(s) in class {class_name}"
            )
            return None

        if class_name == "ij.macro.Interpreter":
            if method_name == "isBatchMode" and n == 0:
                return _fmt(Interpreter.is_batch_mode())
            if method_name == "setBatchMode" and n == 1:
                Interpreter.set_batch_mode(args[0].lower() == "true")
                return None
            self.interp.error(
                f"Could not find the method {method_name} with {n} parameter(s) in class {class_name}"
            )
            return None

        self.interp.error(f"Could not load class {class_name}")    # :4635
        return None                                               # :4636

    @staticmethod
    def register_extensions(extensions: MacroExtension) -> None:
        """`Functions.registerExtensions(MacroExtension)`, `Functions.java:5122-5135`."""
        from pyfiji.ij1 import options
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import Interpreter

        if options.debug_mode:                                    # :5123
            IJ.log("registerExtensions")
        interp = Interpreter.get_instance()                       # :5124
        if interp is None:                                        # :5125
            IJ.error("Macro must be running to install macro extensions")  # :5126
            return                                                # :5127
        interp.pgm.extensionRegistry = {}                         # :5129
        get_fns = getattr(extensions, "get_extension_functions", None)
        if get_fns is None or (
            getattr(type(extensions), "get_extension_functions", None)
            is MacroExtension.get_extension_functions
            and hasattr(extensions, "getExtensionFunctions")
        ):
            get_fns = extensions.getExtensionFunctions
        descriptors = get_fns()                                   # :5130
        for i, desc in enumerate(descriptors):                    # :5131
            interp.pgm.extensionRegistry[desc.name] = desc        # :5132
            if options.debug_mode:                                # :5133
                IJ.log(f"  {i} {desc.name}")

    def do_ext(self) -> str | None:
        """`Functions.doExt()`, `Functions.java:5137-5158` — `Ext.<member>(...)`."""
        from pyfiji.ij1.ij import IJ

        self.interp.get_token()                                   # :5138
        if self.interp.token != ord('.'):                         # :5139
            self.interp.error("'.' expected")                     # :5140
        self.interp.get_token()                                   # :5141
        if self.interp.token not in (
            mc.WORD, mc.STRING_FUNCTION, mc.NUMERIC_FUNCTION, mc.PREDEFINED_FUNCTION,
        ):                                                        # :5142
            self.interp.error("Function name expected: ")         # :5143
        name = self.interp.tokenString                            # :5144
        if name == "install":                                     # :5145
            plugin = IJ.run_plug_in(self.get_string_arg(), "")    # :5146
            if plugin is None:                                    # :5147
                self.interp.error("Plugin not found")
            return None                                           # :5148
        registry = getattr(self.pgm, "extensionRegistry", None)   # :5150-5151
        desc = registry.get(name) if registry is not None else None  # :5152
        if desc is None:                                          # :5153
            self.interp.error("Unrecognized Ext function")        # :5154
            return None                                           # :5155
        return desc.dispatch(self)                                # :5157


class MacroExtension:
    """`ij.macro.MacroExtension`, `MacroExtension.java:3-14`."""

    ARG_STRING = 0x01                                             # :4
    ARG_NUMBER = 0x02                                             # :5
    ARG_ARRAY = 0x04                                              # :6
    ARG_OUTPUT = 0x10                                             # :8
    ARG_OPTIONAL = 0x20                                           # :9

    def handle_extension(self, name: str, args: list | None) -> str | None:
        """`handleExtension(String, Object[])`, `MacroExtension.java:11`."""
        raise NotImplementedError

    def get_extension_functions(self) -> list[ExtensionDescriptor]:
        """`getExtensionFunctions()`, `MacroExtension.java:13`."""
        raise NotImplementedError


class ExtensionDescriptor:
    """`ij.macro.ExtensionDescriptor`, `ExtensionDescriptor.java:5-298`."""

    def __init__(self, the_name: str, the_arg_types: list[int], the_handler: MacroExtension):
        self.name = the_name                                      # :11
        self.arg_types = list(the_arg_types)                      # :12
        self.handler = the_handler                                # :13

    @property
    def argTypes(self) -> list[int]:
        return self.arg_types

    @classmethod
    def new_descriptor(cls, the_name: str, the_handler: MacroExtension, *types) -> ExtensionDescriptor:
        """`ExtensionDescriptor.newDescriptor`, `ExtensionDescriptor.java:16-52`."""
        if len(types) == 1 and isinstance(types[0], (list, tuple)):
            arg_types = [int(t) for t in types[0]]                # :17-20, :46-49
        else:
            arg_types = [int(t) for t in types]                   # :25-43
        return cls(the_name, arg_types, the_handler)              # :22

    @staticmethod
    def is_optional_arg(arg_type: int) -> bool:
        """`isOptionalArg(int)`, `ExtensionDescriptor.java:54-56`."""
        return (arg_type & MacroExtension.ARG_OPTIONAL) == MacroExtension.ARG_OPTIONAL

    @staticmethod
    def is_output_arg(arg_type: int) -> bool:
        """`isOutputArg(int)`, `ExtensionDescriptor.java:58-60`."""
        return (arg_type & MacroExtension.ARG_OUTPUT) == MacroExtension.ARG_OUTPUT

    @staticmethod
    def get_raw_type(arg_type: int) -> int:
        """`getRawType(int)`, `ExtensionDescriptor.java:62-64`."""
        return arg_type & ~(MacroExtension.ARG_OUTPUT | MacroExtension.ARG_OPTIONAL)

    def check_arguments(self, args: list | tuple) -> bool:
        """`checkArguments(Object[])`, `ExtensionDescriptor.java:66-95`."""
        for i, arg_type in enumerate(self.arg_types):             # :67
            optional = self.is_optional_arg(arg_type)             # :68
            output = self.is_output_arg(arg_type)                 # :69
            raw_type = self.get_raw_type(arg_type)                # :71
            if i >= len(args):                                    # :73
                return optional                                   # :74
            val = args[i]
            if raw_type == MacroExtension.ARG_STRING:             # :77
                if output:
                    if not (isinstance(val, list) and len(val) > 0 and isinstance(val[0], str)):
                        return False
                elif not isinstance(val, str):
                    return False
            elif raw_type == MacroExtension.ARG_NUMBER:           # :83
                if output:
                    if not (isinstance(val, list) and len(val) > 0 and isinstance(val[0], (int, float))):
                        return False
                elif not isinstance(val, (int, float)) or isinstance(val, bool):
                    return False
            elif raw_type == MacroExtension.ARG_ARRAY:            # :89
                if not isinstance(val, list):
                    return False
        return True                                               # :94

    @staticmethod
    def get_type_name(arg_type: int) -> str:
        """`getTypeName(int)`, `ExtensionDescriptor.java:97-108`."""
        raw = ExtensionDescriptor.get_raw_type(arg_type)
        if raw == MacroExtension.ARG_STRING:
            return "string"
        if raw == MacroExtension.ARG_NUMBER:
            return "number"
        if raw == MacroExtension.ARG_ARRAY:
            return "array"
        return "unknown"

    @staticmethod
    def _get_variable_typename(var_type: int) -> str:
        """`getVariableTypename(int)`, `ExtensionDescriptor.java:110-121`."""
        from pyfiji.ij1 import variable as variable_module

        if var_type == variable_module.STRING:
            return "string"
        if var_type == variable_module.VALUE:
            return "number"
        if var_type == variable_module.ARRAY:
            return "array"
        return "unknown"

    @staticmethod
    def _convert_array(array: list[Variable]) -> list:
        """`convertArray(Variable[])`, `ExtensionDescriptor.java:124-143`."""
        from pyfiji.ij1 import variable as variable_module

        out = []                                                  # :125
        for elem in array:                                        # :126
            t = elem.get_type()                                   # :127
            if t == variable_module.STRING:                       # :128
                out.append(elem.get_string())                     # :129
            elif t == variable_module.VALUE:                      # :131
                out.append(float(elem.get_value()))               # :132
            elif t == variable_module.ARRAY:                      # :134
                out.append(ExtensionDescriptor._convert_array(elem.get_array()))  # :135
            else:
                out.append(None)                                  # :138
        return out                                                # :142

    def parse_argument_list(self, func: Functions) -> list[Variable] | None:
        """`parseArgumentList(Functions)`, `ExtensionDescriptor.java:145-187`."""
        interp = func.interp                                      # :146
        v_list: list[Variable] = []                               # :148
        i = 0                                                     # :149
        while True:
            if i >= len(self.arg_types):                          # :151
                interp.error(f"too many arguments (expected {len(self.arg_types)})")  # :152
                return None                                       # :153
            output = self.is_output_arg(self.arg_types[i])        # :155
            if output:                                            # :158
                v = func.get_variable()                           # :159
            else:
                v = Variable()                                    # :161
                raw = self.get_raw_type(self.arg_types[i])        # :162
                if raw == MacroExtension.ARG_STRING:              # :163
                    v.set_string(func.get_string())               # :164
                elif raw == MacroExtension.ARG_NUMBER:            # :166
                    v.set_value(interp.get_expression())          # :167
                elif raw == MacroExtension.ARG_ARRAY:             # :169
                    v.set_array(func.get_array())                 # :170
            v_list.append(v)                                      # :174
            i += 1                                                # :175
            interp.get_token()                                    # :176
            if interp.token != ord(','):                          # :177
                break
        if interp.token != ord(')'):                              # :179
            interp.error("')' expected")                          # :180
        if i < len(self.arg_types) and not self.is_optional_arg(self.arg_types[i]):  # :182
            interp.error(f"too few arguments, expected {len(self.arg_types)} but found {i}")  # :183
        return v_list                                             # :186

    @staticmethod
    def convert_variable(interp, raw_type: int, var: Variable | None):
        """`convertVariable(Interpreter, int, Variable)`, `ExtensionDescriptor.java:190-230`."""
        from pyfiji.ij1 import variable as variable_module

        if var is None:                                           # :194
            return None                                           # :195
        typ = ExtensionDescriptor.get_raw_type(raw_type)          # :191
        output = ExtensionDescriptor.is_output_arg(raw_type)      # :192
        vtype = var.get_type()
        if typ == MacroExtension.ARG_STRING:                      # :198
            if not output and vtype != variable_module.STRING:    # :199
                interp.error(
                    "Expected string, but variable type is "
                    + ExtensionDescriptor._get_variable_typename(vtype)
                )                                                 # :200
                return None                                       # :201
            if output:                                            # :203
                s = var.get_string()                              # :204
                if s is None:                                     # :205
                    s = ""
                return [s]                                        # :206
            return var.get_string()                               # :208
        if typ == MacroExtension.ARG_NUMBER:                      # :210
            if vtype != variable_module.VALUE:                    # :211
                interp.error(
                    "Expected number, but variable type is "
                    + ExtensionDescriptor._get_variable_typename(vtype)
                )                                                 # :212
                return None                                       # :213
            if output:                                            # :215
                return [float(var.get_value())]                   # :216
            return float(var.get_value())                         # :218
        if typ == MacroExtension.ARG_ARRAY:                       # :220
            if vtype != variable_module.ARRAY:                    # :221
                interp.error(
                    "Expected array, but variable type is "
                    + ExtensionDescriptor._get_variable_typename(vtype)
                )                                                 # :222
                return None                                       # :223
            return ExtensionDescriptor._convert_array(var.get_array())  # :225
        interp.error(f"Unknown descriptor type {typ} ({raw_type})")  # :227
        return None                                               # :228

    @staticmethod
    def convert_output_type(variable: Variable, obj, arg_type: int | None = None) -> None:
        """`convertOutputType(Variable, Object)`, `ExtensionDescriptor.java:232-248`."""
        raw = ExtensionDescriptor.get_raw_type(arg_type) if arg_type is not None else None
        if raw == MacroExtension.ARG_STRING or (
            raw is None and isinstance(obj, list) and len(obj) == 1 and isinstance(obj[0], str)
        ):                                                        # :233-235
            variable.set_string(obj[0])
        elif raw == MacroExtension.ARG_NUMBER or (
            raw is None and isinstance(obj, list) and len(obj) == 1
            and isinstance(obj[0], (int, float)) and not isinstance(obj[0], bool)
        ):                                                        # :236-238
            variable.set_value(float(obj[0]))
        elif isinstance(obj, str):
            variable.set_string(obj)
        elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
            variable.set_value(float(obj))
        elif isinstance(obj, list):                               # :239-247
            v_arr = []
            for item in obj:
                elem = Variable()
                ExtensionDescriptor.convert_output_type(elem, item)
                v_arr.append(elem)
            variable.set_array(v_arr)

    def dispatch(self, func: Functions) -> str | None:
        """`ExtensionDescriptor.dispatch(Functions)`, `ExtensionDescriptor.java:250-297`."""
        interp = func.interp                                      # :251
        handle = getattr(self.handler, "handle_extension", None)
        if handle is None or (
            getattr(type(self.handler), "handle_extension", None)
            is MacroExtension.handle_extension
            and hasattr(self.handler, "handleExtension")
        ):
            handle = self.handler.handleExtension

        if len(self.arg_types) == 0:                              # :253
            interp.get_parens()                                   # :254
            return handle(self.name, None)                        # :255
        interp.get_left_paren()                                   # :257
        v_args = None                                             # :259
        nxt = interp.next_token()                                 # :260
        if nxt != ord(')'):                                       # :261
            v_args = self.parse_argument_list(func)               # :262
        args = [None] * len(self.arg_types)                       # :270
        if v_args is None and len(self.arg_types) > 0:            # :271
            interp.error("Argument expected")                     # :272
            return None                                           # :273
        for i, arg_type in enumerate(self.arg_types):             # :276
            if i >= len(v_args):                                  # :277
                if not self.is_optional_arg(arg_type):            # :278
                    interp.error(
                        f"Expected argument {i + 1} of type "
                        + ExtensionDescriptor.get_type_name(arg_type)
                    )                                             # :279
                    return None                                   # :280
                break                                             # :282
            args[i] = ExtensionDescriptor.convert_variable(interp, arg_type, v_args[i])  # :285
        ret_val = handle(self.name, args)                         # :288
        for i, arg_type in enumerate(self.arg_types):             # :289
            if i >= len(v_args):                                  # :290
                break
            if self.is_output_arg(arg_type):                      # :291
                ExtensionDescriptor.convert_output_type(v_args[i], args[i], arg_type)  # :292
        return ret_val                                            # :296


def _jint(v: float) -> int:
    """`(int)aDouble` — the narrowing cast every argument in this file takes on its way
    from the macro language's one numeric type to an ij1 `int`.

    `java_math.cast_int` is the whole of it: round toward zero, saturate at
    `Integer.MIN_VALUE`/`MAX_VALUE`, and NaN is 0. Python's `int()` agrees on the first
    and raises on the other two, which is why this is a named function and not a builtin
    at eighteen call sites.

    Spelled apart from `_jbyte` below, which is this followed by a mask.
    [#612](https://github.com/aseeber/PyFiji/issues/612).
    """
    return java_math.cast_int(v)


def _jbyte(v: float) -> int:
    """`(byte)aDouble`, as the unsigned 0..255 a palette entry holds.

    JLS 5.1.3: a narrowing double-to-byte conversion is **two** conversions, double to
    `int` and then `int` to `byte`. The first rounds toward zero and *saturates* — NaN is
    0, anything above `Integer.MAX_VALUE` is `Integer.MAX_VALUE` — and the second keeps the
    low eight bits. The saturation is what makes `1e10` and `-1e10` land on opposite
    answers (255 and 0) where a modulo would give the same one for both.

    `java_math.cast_int` is the first half; the mask is the second, read back unsigned
    because `Variable(byte[])` hands it back that way (`Variable.java:38-42`).
    """
    return java_math.cast_int(v) & 0xFF


def _parse_double(s) -> float:
    """`Functions.parseDouble(String)`, `:3634-3639` — **and it truncates at a space.**

    Four statements, and the third is the one a reader would not predict: `if
    (s.indexOf(' ')!=-1) s = s.substring(0, s.indexOf(' '))`, so `parseInt("12 34")` is 12
    and not NaN. ij1 reads the first word of a string that may carry units.

    **`null` is 0.0 here and NaN in `Tools.parseDouble`** (`:3635`), which is the second
    surprise: the two functions this close together disagree about the empty case, and
    this is the one `parseInt` calls.

    `histogram.parse_double` is `ij.util.Tools.parseDouble(String, double)`, which this
    delegates to with ij1's own NaN default (`Tools.java:203-205`). Its divergence from
    `Double.parseDouble` is Python's underscore grouping — `float("1_0")` is 10.0 and
    `Double.parseDouble("1_0")` throws — which no caller of `parseInt` in `ij.jar`'s
    macros can produce and which is named here rather than guarded, because the guard
    would be a line nothing executes.
    """
    if s is None:                                                 # :3635
        return 0.0
    from pyfiji.ij1.histogram import parse_double as tools_parse_double

    s = s.strip()                                                 # :3636
    if ' ' in s:                                                  # :3637
        s = s[:s.index(' ')]
    return tools_parse_double(s)                                  # :3638


def _jfloor(v: float) -> float:
    """`Math.floor` as a `double` — infinities and NaN pass through where `math.floor`
    raises or narrows to an `int`."""
    if math.isnan(v) or math.isinf(v):
        return v
    return float(math.floor(v))


def _jpow(a: float, b: float) -> float:
    """`Math.pow` — total where Python's `**` raises.

    `pow(-8, 1/3)` is NaN in Java (a negative base with a non-integral exponent) and a
    `complex` or a `ValueError` in Python depending on how it is spelled; `pow(0,0)` is
    1.0 in both. The reference drives `pow_00`, `pow_negfrac` and `pow_neg1`.
    """
    try:
        result = math.pow(a, b)
    except (ValueError, OverflowError):
        if a < 0 and not float(b).is_integer() and not math.isinf(b):
            return float("nan")
        return math.inf
    return result
