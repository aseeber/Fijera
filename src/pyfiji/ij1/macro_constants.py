"""TRANSCRIPTION — ij/macro/MacroConstants.java, the macro language's token vocabulary.

A Java interface with no methods: 143 lines of `static final` that `Tokenizer`, `Program`,
`Interpreter` and `Functions` all implement so they can spell the numbers unqualified. Here
it is a module, and the four classes import from it.

**The numbers are the transcription and not an implementation detail.** A token and a
symbol-table address are packed into one 32-bit `int` — `:8`'s `TOK_SHIFT=12,
TOK_MASK=0xfff` — so `code[i]` is `token + (address<<12)` and any renumbering of the token
constants changes every integer in a tokenized program. `docs/wayfinder/macro-reference.tsv`'s
`tok` group records those raw ints as ij1 built them, which is why this file's values are
graded rather than trusted.

**The six name tables are ordered and the order is the symbol table.** `Program`'s
constructor adds keywords, then `functions`, then `numericFunctions`, then
`stringFunctions`, then `arrayFunctions`, then `variableFunctions`, each in list order, so a
word's index in the system table is a function of where it sits in these tuples. Get one
entry out of order and every address above it shifts; the reference's `sysLoc` cell is 225
on every case, which is `15+103+60+34+8+6-1`.

**`functions` has 104 names and the id range has 105 slots.** `SET_BATCH_MODE=355` is
followed by `SET_JUSTIFICATION=357` — 356 is unused in the 1.54p tree — so counting the
range rather than the tuple gives a system table one entry too long. That is the kind of
thing the `sysLoc` cell exists to catch.

[#578](https://github.com/aseeber/PyFiji/issues/578). Findings in
`docs/wayfinder/macro-language.md`.
"""
from __future__ import annotations

#: `:8` — the token is the low 12 bits of `code[i]` and the symbol-table address the rest.
TOK_SHIFT = 12
TOK_MASK = 0xFFF

# `:10-12` — the multi-character operators, which the tokenizer folds into one token each.
# Every one of them is below 32, which `Program.decodeToken:200` relies on.
PLUS_PLUS = 1
MINUS_MINUS = 2
EQ = 3
NEQ = 4
GT = 5
GTE = 6
LT = 7
LTE = 8
PLUS_EQUAL = 9
MINUS_EQUAL = 10
MUL_EQUAL = 11
DIV_EQUAL = 12
LOGICAL_AND = 13
LOGICAL_OR = 14
SHIFT_RIGHT = 15
SHIFT_LEFT = 16

# `:15-17` — token types. A single-character token *is* its own character code, so these all
# start above 127 to stay clear of them; `Interpreter.getToken:238` is `if (token<=127) return`,
# which is how a `;` carries no symbol-table address.
EOF = 128
WORD = 129
NUMBER = 130
NOP = 131
STRING_CONSTANT = 133
PREDEFINED_FUNCTION = 134
NUMERIC_FUNCTION = 135
STRING_FUNCTION = 136
ARRAY_FUNCTION = 137
USER_FUNCTION = 138
ARRAY = 139
VARIABLE_FUNCTION = 140

# `:22-23` — keywords.
MACRO = 200
VAR = 201
IF = 202
ELSE = 203
WHILE = 204
DO = 205
FOR = 206
FUNCTION = 207
RETURN = 208
TRUE = 209
FALSE = 210
PI = 211
NaN = 212
BREAK = 213
CONTINUE = 214

#: `:20-21`, in order.
KEYWORDS = ("macro", "var", "if", "else", "while", "do", "for", "function",
            "return", "true", "false", "PI", "NaN", "break", "continue")
#: `:24-25`.
KEYWORD_IDS = (MACRO, VAR, IF, ELSE, WHILE, DO, FOR, FUNCTION,
               RETURN, TRUE, FALSE, PI, NaN, BREAK, CONTINUE)

#: `:45-61` — "functions that don't return a value", ids 300-403 at `:28-44`. Spelled as a
#: name/id pair tuple rather than two parallel tuples because ij1's two lists are only
#: parallel by maintenance, and `Symbol.getFunctionType:20-21` keys the whole 300..999 band
#: on `PREDEFINED_FUNCTION` regardless of which id it is.
#: `:28-44` — the `PREDEFINED_FUNCTION` ids this port names, because a built arm or a
#: refusal spells them. The rest live only in `PREDEFINED_FUNCTIONS` below, which is what
#: the symbol table is built from. [#586](https://github.com/aseeber/PyFiji/issues/586)
#: added the five `macros/InvertAllLuts.txt` calls.
#: [#596](https://github.com/aseeber/PyFiji/issues/596) added the seven
#: `macros/MeasureStack.txt` calls that live in this band.
#: [#604](https://github.com/aseeber/PyFiji/issues/604) added the three
#: `macros/Search.txt` calls that live in it -- `print`, `showStatus` and `showProgress`.
#: [#612](https://github.com/aseeber/PyFiji/issues/612) added the ten
#: `macros/ShowAllLuts.txt` calls that live in it. Nine are the drawing block and one,
#: `setLineWidth`, is a **passenger**: `setColor`'s `getProcessor()` latch
#: (`Functions.java:924-936`) reads `globalLineWidth`, which only that built-in writes, so
#: the id has to be named to say the field is still unwritten.
RUN = 300
SELECT_WINDOW = 302
WAIT = 303
RESET_MIN_MAX = 305
PRINT = 307
#: `:34`. Named only because ij1 writes `case PRINT: case WRITE:` as one arm (`:105`) and a
#: port that collapsed the two would be claiming a choice ij1 does not make.
WRITE = 308
SET_MIN_MAX = 310
SET_THRESHOLD = 311
SET_FOREGROUND_COLOR = 313
SET_BACKGROUND_COLOR = 314
MAKE_LINE = 315
MAKE_OVAL = 316
MAKE_RECTANGLE = 317
REQUIRES = 322
UPDATE_DISPLAY = 324
DRAW_STRING = 325
SHOW_STATUS = 328
SHOW_PROGRESS = 329
PUT_PIXEL = 331
SET_PIXEL = 332
SET_COLOR = 336
SET_LINE_WIDTH = 337
SELECT_IMAGE = 339
EXIT = 340
GET_VOXEL_SIZE = 344
GET_STATISTICS = 346
GET_LUT = 348
SET_LUT = 349
SET_RESULT = 353
UPDATE_RESULTS = 354
SET_BATCH_MODE = 355
SET_JUSTIFICATION = 357
GET_THRESHOLD = 359
GET_PIXEL_SIZE = 360
SAVE_SETTINGS = 362
RESTORE_SETTINGS = 363
OPEN = 365
SET_FONT = 366
CLOSE = 368
SET_SLICE = 369
NEW_IMAGE = 370
SAVE_AS = 371
SET_AUTO_THRESHOLD = 373
RENAME = 374
GET_RAW_STATISTICS = 377
MAKE_POLYGON = 386
SET_OPTION = 391
GET_DIMENSIONS = 394

PREDEFINED_FUNCTIONS = (
    ("run", 300), ("invert", 301), ("selectWindow", 302), ("wait", 303), ("beep", 304),
    ("resetMinAndMax", 305), ("resetThreshold", 306), ("print", 307), ("write", 308),
    ("doWand", 309), ("setMinAndMax", 310), ("setThreshold", 311), ("setTool", 312),
    ("setForegroundColor", 313), ("setBackgroundColor", 314), ("makeLine", 315),
    ("makeOval", 316), ("makeRectangle", 317), ("dump", 318), ("moveTo", 319),
    ("lineTo", 320), ("drawLine", 321), ("requires", 322), ("autoUpdate", 323),
    ("updateDisplay", 324), ("drawString", 325), ("setPasteMode", 326), ("doCommand", 327),
    ("showStatus", 328), ("showProgress", 329), ("showMessage", 330), ("putPixel", 331),
    ("setPixel", 332), ("snapshot", 333), ("reset", 334), ("fill", 335), ("setColor", 336),
    ("setLineWidth", 337), ("changeValues", 338), ("selectImage", 339), ("exit", 340),
    ("setLocation", 341), ("getCursorLoc", 342), ("getLine", 343), ("getVoxelSize", 344),
    ("getHistogram", 345), ("getStatistics", 346), ("getBoundingRect", 347), ("getLut", 348),
    ("setLut", 349), ("getSelectionCoordinates", 350), ("showMessageWithCancel", 351),
    ("makeSelection", 352), ("setResult", 353), ("updateResults", 354), ("setBatchMode", 355),
    ("setJustification", 357), ("setZCoordinate", 358), ("getThreshold", 359),
    ("getPixelSize", 360), ("setupUndo", 361), ("saveSettings", 362), ("restoreSettings", 363),
    ("setKeyDown", 364), ("open", 365), ("setFont", 366), ("getMinAndMax", 367),
    ("close", 368), ("setSlice", 369), ("newImage", 370), ("saveAs", 371), ("save", 372),
    ("setAutoThreshold", 373), ("rename", 374), ("getSelectionBounds", 375),
    ("fillRect", 376), ("getRawStatistics", 377), ("floodFill", 378),
    ("restorePreviousTool", 379), ("setVoxelSize", 380), ("getLocationAndSize", 381),
    ("getDateAndTime", 382), ("setMetadata", 383), ("imageCalculator", 384),
    ("setRGBWeights", 385), ("makePolygon", 386), ("setSelectionName", 387),
    ("drawRect", 388), ("drawOval", 389), ("fillOval", 390), ("setOption", 391),
    ("showText", 392), ("setSelectionLocation", 393), ("getDimensions", 394),
    ("waitForUser", 395), ("makePoint", 396), ("makeText", 397), ("makeEllipse", 398),
    ("getDisplayedArea", 399), ("toScaled", 400), ("toUnscaled", 401), ("makeArrow", 402),
    ("makeRotatedRectangle", 403),
)

# `:81-89` — the numeric functions this port names. Only the ids a built arm or a refusal
# spells are given a module constant; the rest live in `NUMERIC_FUNCTIONS` below, which is
# what the symbol table is built from.
GET_PIXEL = 1000
ABS = 1001
COS = 1002
EXP = 1003
FLOOR = 1004
LOG = 1005
MAX_OF = 1006
MIN_OF = 1007
POW = 1008
ROUND = 1009
SIN = 1010
SQRT = 1011
TAN = 1012
GET_TIME = 1013
GET_WIDTH = 1014
GET_HEIGHT = 1015
GET_RESULT = 1017
GET_RESULTS_COUNT = 1018
NIMAGES = 1020
NSLICES = 1021
LENGTH_OF = 1022
NRESULTS = 1023
BIT_DEPTH = 1025
ATAN = 1027
IS_OPEN = 1028
INDEX_OF = 1030
LAST_INDEX_OF = 1031
CHAR_CODE_AT = 1032
STARTS_WITH = 1034
ENDS_WITH = 1035
ATAN2 = 1036
PARSE_INT = 1039
PARSE_FLOAT = 1040
GET_SLICE_NUMBER = 1042
ASIN = 1046
ACOS = 1047
IS = 1050
GET_VALUE = 1051
STACK = 1052
MATCHES = 1053
OVERLAY = 1056
MATH = 1059

#: `:90-98` paired with `:99-107`.
NUMERIC_FUNCTIONS = (
    ("getPixel", 1000), ("abs", 1001), ("cos", 1002), ("exp", 1003), ("floor", 1004),
    ("log", 1005), ("maxOf", 1006), ("minOf", 1007), ("pow", 1008), ("round", 1009),
    ("sin", 1010), ("sqrt", 1011), ("tan", 1012), ("getTime", 1013), ("getWidth", 1014),
    ("getHeight", 1015), ("random", 1016), ("getResult", 1017), ("getResultsCount", 1018),
    ("getNumber", 1019), ("nImages", 1020), ("nSlices", 1021), ("lengthOf", 1022),
    ("nResults", 1023), ("getImageID", 1024), ("bitDepth", 1025), ("selectionType", 1026),
    ("atan", 1027), ("isOpen", 1028), ("isActive", 1029), ("indexOf", 1030),
    ("lastIndexOf", 1031), ("charCodeAt", 1032), ("getBoolean", 1033), ("startsWith", 1034),
    ("endsWith", 1035), ("atan2", 1036), ("isNaN", 1037), ("getZoom", 1038),
    ("parseInt", 1039), ("parseFloat", 1040), ("isKeyDown", 1041), ("getSliceNumber", 1042),
    ("screenWidth", 1043), ("screenHeight", 1044), ("calibrate", 1045), ("asin", 1046),
    ("acos", 1047), ("roiManager", 1048), ("toolID", 1049), ("is", 1050), ("getValue", 1051),
    ("Stack", 1052), ("matches", 1053), ("getStringWidth", 1054), ("Fit", 1055),
    ("Overlay", 1056), ("selectionContains", 1057), ("Plot", 1058), ("Math", 1059),
)

# `:110-115` — the string functions this port names.
D2S = 2000
TO_HEX = 2001
TO_BINARY = 2002
GET_TITLE = 2003
GET_STRING = 2004
SUBSTRING = 2005
FROM_CHAR_CODE = 2006
GET_DIRECTORY = 2008
GET_ARGUMENT = 2009
TO_LOWER_CASE = 2011
TO_UPPER_CASE = 2012
TO_STRING = 2015
REPLACE = 2016
DIALOG = 2017
FILE = 2019
GET_RESULT_LABEL = 2022
CALL = 2023
STRING = 2024
EXT = 2025
LIST = 2027
IJ_CALL = 2029
GET_RESULT_STRING = 2030
GET_DIR = 2031
TRIM = 2032
CHARAT = 2033

#: `:117-122` paired with `:123-128`.
STRING_FUNCTIONS = (
    ("d2s", 2000), ("toHex", 2001), ("toBinary", 2002), ("getTitle", 2003),
    ("getString", 2004), ("substring", 2005), ("fromCharCode", 2006), ("getInfo", 2007),
    ("getDirectory", 2008), ("getArgument", 2009), ("getImageInfo", 2010),
    ("toLowerCase", 2011), ("toUpperCase", 2012), ("runMacro", 2013), ("eval", 2014),
    ("toString", 2015), ("replace", 2016), ("Dialog", 2017), ("getMetadata", 2018),
    ("File", 2019), ("selectionName", 2020), ("getVersion", 2021), ("getResultLabel", 2022),
    ("call", 2023), ("String", 2024), ("Ext", 2025), ("exec", 2026), ("List", 2027),
    ("debug", 2028), ("IJ", 2029), ("getResultString", 2030), ("getDir", 2031),
    ("trim", 2032), ("charAt", 2033),
)

# `:131-132`.
GET_PROFILE = 3000
NEW_ARRAY = 3001
SPLIT = 3002
GET_FILE_LIST = 3003
GET_LIST = 3006
ARRAY_FUNC = 3007

#: `:133-136`.
ARRAY_FUNCTIONS = (
    ("getProfile", 3000), ("newArray", 3001), ("split", 3002), ("getFileList", 3003),
    ("getFontList", 3004), ("newMenu", 3005), ("getList", 3006), ("Array", 3007),
)

# `:139`.
TABLE = 4000
ROI = 4001
ROI_MANAGER2 = 4002
PROPERTY = 4003
IMAGE = 4004
COLOR = 4005

#: `:140-141`.
VARIABLE_FUNCTIONS = (
    ("Table", 4000), ("Roi", 4001), ("RoiManager", 4002), ("Property", 4003),
    ("Image", 4004), ("Color", 4005),
)

#: The six tables in the order `Program.__init__` adds them, which is the order that decides
#: every symbol-table address. Keywords carry their own ids; the other five bands are typed
#: by `Symbol.get_function_type` off the id alone.
SYSTEM_TABLES = (
    tuple(zip(KEYWORDS, KEYWORD_IDS, strict=False)),
    PREDEFINED_FUNCTIONS,
    NUMERIC_FUNCTIONS,
    STRING_FUNCTIONS,
    ARRAY_FUNCTIONS,
    VARIABLE_FUNCTIONS,
)

#: What every id in the language maps back to, for a refusal that wants to name the built-in
#: a macro reached rather than its number. Built from the five function tables because a
#: hand-written second copy is a second thing to keep true.
FUNCTION_NAMES = {
    identifier: name
    for table in SYSTEM_TABLES[1:]
    for name, identifier in table
}
