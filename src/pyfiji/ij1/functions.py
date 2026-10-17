"""TRANSCRIPTION — ij/macro/Functions.java, the macro language's built-in library.

8,471 lines in ij1 and the largest class in `ij/macro/`. This is the **core's** slice of
it: the twelve one-argument math functions, the four two-argument ones, `getPixel`,
`newArray` and the four string members a number has to go through to be printed. Every
other built-in is refused **by its own name**, so a macro that reaches one says which one.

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
* **Every built-in outside the list above** — about 400 of them, refused through
  `_refuse(identifier)`, which names the function by the spelling a macro used. The bands
  are whole: `do_function` (the 104 `PREDEFINED_FUNCTIONS`, which are the ones that return
  nothing and act on ImageJ) and `get_variable_function` (the six `VARIABLE_FUNCTIONS`)
  are refused entire, because neither has a member this row can reach.
* **`getImage`'s window guard** (`:911-912`) — `imp.getWindow()==null && IJ.getInstance()
  !=null && !isBatchMode() && getTempCurrentImage()==null` throws `MACRO_CANCELED`. Three
  of the four conjuncts have no counterpart in this port and the fourth is always false
  on the path `ImageMath.applyMacro` takes, which installs a temp current image at `:234`.
* **`getProcessor`'s colour and line-width latching** (`:924-936`) — `globalLineWidth`,
  `globalColor` and `globalValue`, which `setColor`, `setLineWidth` and `setForegroundColor`
  write. All three setters are refused, so none of the three can be non-default.
* **`resetImage`, `defaultImp`/`defaultIP` caching, `fontSet`, `writer`, `roiManager`,
  `resultsPending`, `unUpdatedTable` and `plot`** — the state `Interpreter.finishUp` tears
  down, named absent there as well.

[#578](https://github.com/aseeber/PyFiji/issues/578). Findings in
`docs/wayfinder/macro-language.md`.
"""
from __future__ import annotations

import math
import re

from pyfiji.ij1 import java_math
from pyfiji.ij1 import macro_constants as mc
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


class Functions:
    """`:30-8471`, sliced to the core."""

    def __init__(self, interp, pgm):
        self.interp = interp
        self.pgm = pgm
        #: `:80` — `true` unless `setOption("ExpandableArrays", false)`, and the setter is
        #: refused, so it cannot be false. It is a field and not a constant because
        #: `Interpreter.do_array_element_assignment:950` reads it to decide whether an
        #: out-of-range write grows the array or errors, and a reader of that line should
        #: find the flag rather than a `True`.
        self.expandableArrays = True

    # -- the five dispatchers ------------------------------------------------------------

    def get_function_value(self, identifier: int) -> float:
        """`getFunctionValue`, `:196-249` — the `NUMERIC_FUNCTION` band."""
        if identifier == mc.GET_PIXEL:
            return self.get_pixel()
        if identifier in _MATH1:
            return self.math(identifier)
        if identifier in _MATH2:
            return self.math2(identifier)
        self._refuse(identifier, "a numeric built-in")
        return 0.0

    def get_string_function(self, identifier: int) -> str:
        """`getStringFunction`, `:251-…` — the `STRING_FUNCTION` band."""
        if identifier == mc.D2S:
            return self.d2s()
        if identifier == mc.SUBSTRING:
            return self.substring(None)
        if identifier == mc.TO_LOWER_CASE:
            from pyfiji.ij1.interpreter import _to_lower_us

            return _to_lower_us(self.get_string_arg())
        if identifier == mc.TO_UPPER_CASE:
            from pyfiji.ij1.interpreter import _to_upper_us

            return _to_upper_us(self.get_string_arg())
        self._refuse(identifier, "a string built-in")
        return ""

    def get_array_function(self, identifier: int):
        """`getArrayFunction` — the `ARRAY_FUNCTION` band."""
        if identifier == mc.NEW_ARRAY:
            return self.new_array()
        self._refuse(identifier, "an array built-in")
        return []

    def get_variable_function(self, identifier: int) -> Variable:
        """The `VARIABLE_FUNCTION` band — `Table`, `Roi`, `RoiManager`, `Property`,
        `Image` and `Color`, all six refused. See the module docstring."""
        self._refuse(identifier, "a Variable-returning built-in")
        return Variable()

    def do_function(self, identifier: int) -> None:
        """`doFunction` — the `PREDEFINED_FUNCTION` band, all 104 refused.

        These are the statements that act on ImageJ and answer nothing: `run`, `print`,
        `setThreshold`, `makeRectangle` and the rest. A pixel expression reaches none of
        them, and each one is a row of its own to build.
        """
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
            f"interpreter core and the sixteen math built-ins; see functions.py's "
            f"docstring for what the core's slice is")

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
        """`:968-1010` — the one image built-in the core carries.

        Two arms, chosen by whether both coordinates are **integral**: integral goes to
        `ip.getPixel(x,y)` (or `getPixelValue` for a float image), fractional to
        interpolation. `ImageMath.applyMacro` turns its `hasGetPixel` flag on when the
        macro mentions this name, and that flag is what makes the filter read from an
        untouched copy — so the function and the flag are one feature.

        The one-argument form (`:996-…`) and the interpolated arms are refused by name:
        this port's `ImageProcessor` has no `getPixelInterpolated`, and a `ColorProcessor`
        reaching here would want the one-argument index form as well.
        """
        self.interp.get_left_paren()
        a1 = self.interp.get_expression()
        plane = self._get_plane()
        value = 0.0
        self.interp.get_token()
        if self.interp.token == ord(','):
            a2 = self.interp.get_expression()
            self.interp.get_right_paren()
            ia1 = java_math.cast_int(a1)
            ia2 = java_math.cast_int(a2)
            if a1 == ia1 and a2 == ia2:
                value = self._pixel_at(plane, ia1, ia2)
            else:
                raise NotTranscribed(
                    "getPixel(x,y) with a fractional coordinate takes "
                    "Functions.java:985-994's interpolating arm, which wants "
                    "ImageProcessor.getPixelInterpolated or getInterpolatedValue; "
                    "neither is in PyFiji's image_processor")
        else:
            if self.interp.token != ord(')'):
                self.interp.error("')' expected")
            raise NotTranscribed(
                "getPixel(index), Functions.java:996-1008 — the one-argument form, which "
                "reads a ColorProcessor's packed int or a one-dimensional index. "
                "`getPixel(x,y)` is what this port builds")
        return value

    @staticmethod
    def _pixel_at(plane, x: int, y: int) -> float:
        """`ip.getPixel(x,y)` for an integer image and `ip.getPixelValue(x,y)` for a float
        one, which is `:980-983`'s `instanceof FloatProcessor` fork.

        Out of bounds answers 0 in both, which is `ImageProcessor.getPixel`'s own contract
        and not a guard added here.
        """
        from pyfiji.ij1 import image_plus

        pixels = plane.pixels
        height, width = pixels.shape[0], pixels.shape[1]
        if x < 0 or y < 0 or x >= width or y >= height:
            return 0.0
        if plane.image_type == image_plus.GRAY32:
            return float(pixels[y, x])
        return float(int(pixels[y, x]))

    def _get_plane(self):
        """`getProcessor()`, `:924-940`, reduced to the plane — see the module docstring
        for the three latched fields that are not here."""
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.temp_current_image
        if imp is None:
            imp = WindowManager.current_image
        if imp is None:
            self.interp.error("There are no images open")
        return imp.processor()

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

    def check_index(self, index: int, lower: int, upper: int) -> None:
        """`:687-690`."""
        if index < lower or index > upper:
            self.interp.error(
                f"Index ({index}) is outside of the {lower}-{upper} range")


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
