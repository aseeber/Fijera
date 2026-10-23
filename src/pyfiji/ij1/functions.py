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
* **`Dialog`'s other twenty-two members and `Table`'s other twenty-nine** — named in
  `Functions.DIALOG_MEMBERS_ABSENT` and `Functions.TABLE_MEMBERS_ABSENT` and refused one by
  one, `STACK_MEMBERS_ABSENT`'s arrangement for the same reason. `Table.setColumn` is the
  one of the fifty a row of this port can reach, and it wants `ResultsTable.setColumn`,
  which `ij1/results_table.py`'s own docstring names absent.
* **Seventeen of `saveSettings`' thirty-four statics** — `Functions.SETTINGS_ABSENT`, and
  `_settings_pairs` is the other half of that declaration. A field this port cannot *read*
  is not restored either, so the pair stays symmetric.
* **Twenty-seven of `setOption`'s forty-one arms** — `Functions.OPTIONS_ABSENT`, refused **in place**
  rather than through a table, because three of the arms are prefixes of each other and
  only ij1's order routes a string to the right one.
* **`Stack`'s other twenty-four members and `Property`'s `setList`** — named in
  `Functions.STACK_MEMBERS_ABSENT` and refused one by one, so a macro reaching the ortho
  views, the calibration block or the display mode says which member it wanted. A name
  ij1 does not have at all is `:5423`'s `Unrecognized Stack function` instead, which is
  the distinction a fall-through would have lost.
* **`CompositeImage.getChannelLut` and `setChannelLut`** — the composite arms of `getLut`
  (`:1994-1995`) and `setLut` (`:2036-2037`). Both specimens of `command-effects.tsv:169`
  are plain stacks, so this row takes neither; a composite image reaching `Invert LUTs`
  raises by name here.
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

[#578](https://github.com/aseeber/PyFiji/issues/578),
[#586](https://github.com/aseeber/PyFiji/issues/586) and
[#596](https://github.com/aseeber/PyFiji/issues/596). Findings in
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
    (mc.GET_PIXEL,) + tuple(_MATH1) + tuple(_MATH2)
    + (mc.IS, mc.STACK, mc.NSLICES,
       mc.D2S, mc.SUBSTRING, mc.TO_LOWER_CASE, mc.TO_UPPER_CASE, mc.DIALOG,
       mc.NEW_ARRAY,
       mc.PROPERTY, mc.TABLE,
       mc.REQUIRES, mc.UPDATE_DISPLAY, mc.GET_LUT, mc.SET_LUT, mc.GET_DIMENSIONS,
       mc.RUN, mc.EXIT, mc.GET_VOXEL_SIZE, mc.SAVE_SETTINGS, mc.RESTORE_SETTINGS,
       mc.SET_SLICE, mc.SET_OPTION))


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
        #: `:2913` — `boolean saveSettingsCalled`, and `:2890-2912`'s thirty-four fields
        #: collapsed into one dict keyed by ij1's own field names. `_settings_pairs` is the
        #: declaration of which of the thirty-four this port has.
        self.saveSettingsCalled = False
        self._settings = {}

    # -- the five dispatchers ------------------------------------------------------------

    def get_function_value(self, identifier: int) -> float:
        """`getFunctionValue`, `:196-249` — the `NUMERIC_FUNCTION` band."""
        if identifier == mc.GET_PIXEL:
            return self.get_pixel()
        if identifier in _MATH1:
            return self.math(identifier)
        if identifier in _MATH2:
            return self.math2(identifier)
        if identifier == mc.IS:
            return self.is_()
        if identifier == mc.STACK:
            return self.do_stack()
        if identifier == mc.NSLICES:
            return self.get_stack_size()                          # :214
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
        if identifier == mc.DIALOG:
            return self.do_dialog()                               # :271
        self._refuse(identifier, "a string built-in")
        return ""

    def get_array_function(self, identifier: int):
        """`getArrayFunction` — the `ARRAY_FUNCTION` band."""
        if identifier == mc.NEW_ARRAY:
            return self.new_array()
        self._refuse(identifier, "an array built-in")
        return []

    def get_variable_function(self, identifier: int) -> Variable:
        """`getVariableFunction`, `:313-328` — `Table`, `Roi`, `RoiManager`, `Property`,
        `Image` and `Color`, of which this slice has `Property`.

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
        elif identifier == mc.SAVE_SETTINGS:
            self.save_settings()                                  # :156
        elif identifier == mc.RESTORE_SETTINGS:
            self.restore_settings()                               # :157
        elif identifier == mc.SET_SLICE:
            self.set_slice()                                      # :163
        elif identifier == mc.SET_OPTION:
            self.set_option()                                     # :182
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
        return imp

    def _get_plane(self):
        """`getProcessor()`, `:924-940`, reduced to the plane — see the module docstring
        for the three latched fields that are not here."""
        return self.get_image().processor()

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

        if self.updateNeeded and len(WindowManager.images) > 0:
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

        Three arms of the source are not here and the reason is one sentence each:
        `imp.isComposite()` (`:1994-1995`) reads `CompositeImage.getChannelLut`, which
        `ij1/composite_image.py` does not have; a `ColorProcessor` is ij1's own error at
        `:1999`; and `cm.getMapSize()` is the palette's own length here, so a LUT shorter
        than 256 comes back short exactly as it does there.
        """
        reds = self.get_first_array_variable()
        greens = self.get_next_array_variable()
        blues = self.get_last_array_variable()
        imp = self.get_image()
        from pyfiji.ij1 import image_plus

        if imp.composite:                                         # :1994-1995
            raise NotTranscribed(
                "getLut on a composite image reads CompositeImage.getChannelLut "
                "(Functions.java:1995), which ij1/composite_image.py does not have; "
                "PyFiji's getLut is the :1996-2001 arm, a plain image's colour model")
        if imp.image_type == image_plus.COLOR_RGB:                # :1999-2000
            self.interp.error("Non-RGB image expected")
        palette = imp.color_model.palette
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
        from pyfiji.ij1 import image_processor
        from pyfiji.ij1 import lut as lut_module

        import numpy as np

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
        if imp.composite:                                         # :2036-2037
            raise NotTranscribed(
                "setLut on a composite image calls CompositeImage.setChannelLut "
                "(Functions.java:2037), which ij1/composite_image.py does not have; "
                "PyFiji's setLut is the :2038 arm, ImageProcessor.setColorModel")
        image_processor.set_color_model(imp, lut_module.Lut(palette))   # :2038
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
            raise NotTranscribed(
                "is(\"caps lock\") reads Toolkit.getLockingKeyState "
                "(Functions.java:4908-4914), a keyboard state no module of ij1/ asks for "
                "and that this port has no toolkit to answer")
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

    #: `:5328-5422`'s members this slice answers, in ij1's own order. Declared as data so a
    #: reader finding a member absent below can tell a refusal from an oversight —
    #: `sync_windows.CONTROL_CHECKBOXES`' rule.
    STACK_MEMBERS = ("size", "isHyperstack", "isHyperStack", "getDimensions",
                     "setPosition", "setChannel", "setSlice", "setFrame", "getPosition")

    #: The other twenty-four, **as a list and not as a fall-through**, because the two
    #: failures are different and ij1 can tell them apart: a member ij1 has and this port
    #: does not raises by name, and a member ij1 does not have at all is `:5420`'s
    #: `Unrecognized Stack function`. A port that answered the second for both would turn
    #: *this is not built here* into *there is no such thing*, which is the one sentence a
    #: refusal must never say by accident.
    STACK_MEMBERS_ABSENT = (
        "stopOrthoViews", "startOrthoViews", "getOrthoViewsID", "getOrthoViewsIDs",
        "setOrthoViews", "getOrthoViews", "getFrameRate", "setFrameRate",
        "getFrameInterval", "setFrameInterval", "setTUnit", "setXUnit", "setYUnit",
        "setZUnit", "getUnits", "setUnits", "setDimensions", "setDisplayMode",
        "getDisplayMode", "setActiveChannels", "getActiveChannels", "toggleChannel",
        "swap", "getStatistics")

    def do_stack(self) -> float:
        """`doStack`, `:5328-5422` — `Stack.<member>`, dispatched on the word after the dot.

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

        **And `:5401-5404`'s `Stack required` is below all nine members here.** A
        single-slice image can still ask any of them; only the display-mode and swap
        members are gated. Transcribed in place so the gate's position is readable.
        """
        self.interp.get_token()
        if self.interp.token != ord('.'):
            self.interp.error("'.' expected")
        self.interp.get_token()
        if self.interp.token not in (mc.WORD, mc.PREDEFINED_FUNCTION):
            self.interp.error("Function name expected: ")
        name = self.interp.tokenString
        nan = float("nan")
        if name == "size":                                        # :5337-5338
            return float(self.get_image().stack_size())
        if name in ("isHyperstack", "isHyperStack"):              # :5339-5340
            return 1.0 if self.get_image().is_hyperstack() else 0.0
        if name == "getDimensions":                               # :5341-5343
            self.get_dimensions()
            return nan
        if name in ("stopOrthoViews", "startOrthoViews", "getOrthoViewsID",
                    "getOrthoViewsIDs", "setOrthoViews", "getOrthoViews"):
            raise NotTranscribed(
                f"Stack.{name} drives ij.plugin.Orthogonal_Views "
                f"(Functions.java:5344-5359), a window class ADR 0002 keeps out of ij1/ "
                f"and that no menu row of this port reaches")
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
        if imp.stack_size() == 1:                                 # :5402-5405
            self.interp.error("Stack required")
        if name in Functions.STACK_MEMBERS_ABSENT:                # :5406-5422
            raise NotTranscribed(
                f"Stack.{name} is one of the twenty-four members of Functions.doStack "
                f"(Functions.java:5344-5421) this port does not have -- the ortho views, "
                f"the calibration block, the stack units, the display mode, the active "
                f"channels, `swap` and `getStatistics`. The nine in "
                f"Functions.STACK_MEMBERS are built")
        self.interp.error("Unrecognized Stack function")          # :5423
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
        if name == "setList":                                     # :8278-8280
            raise NotTranscribed(
                "Property.setList parses a java.util.Properties file out of a string "
                "(Functions.java:8283-8291), a `props.load(InputStream)` this port has no "
                "counterpart for")
        if name == "getList":                                     # :8281-8282
            return Variable(0, 0.0, self._properties_as_string(imp.props))
        self.interp.error("Unrecognized Property function")       # :8280
        return None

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
        `macroInterpreter` static and the reason is in `executer.run_with_options`'s own
        docstring**: the only reader is `IJ.abort`'s guard, whose other disjunct is already
        false here, so the field would be written and never read. `executer.run_with_options`
        is therefore the whole of `:702`.

        `resetImage()` at `:703` is the `defaultImp`/`defaultIP` cache this class does not
        keep — named absent in the module docstring — and `:704-706`'s
        `IJ.setKeyUp(IJ.ALL_KEYS)` with `shiftKeyDown = altKeyDown = false` is the key state
        whose only writer is `setKeyDown`, which is refused. Both are absences this port can
        state rather than guess at: a field no door can make non-default cannot need
        clearing.
        """
        from pyfiji.ij1 import executer

        self.interp.get_left_paren()                              # :692
        arg1 = self.get_string()                                  # :693
        self.interp.get_token()                                   # :694
        if self.interp.token not in (ord(')'), ord(',')):         # :695-696
            self.interp.error("',' or ')'  expected")
        arg2 = None                                               # :697
        if self.interp.token == ord(','):                         # :698-701
            arg2 = self.get_string()
            self.interp.get_right_paren()
        executer.run_with_options(arg1, arg2)                     # :702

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

    #: The seventeen of `saveSettings`' thirty-four statics (`:2890-2913`) this port has no
    #: counterpart for, spelled as ij1 spells them so a reader can line the declaration up
    #: against the source. `_settings_pairs` below is the other half of it, and the two are
    #: one declaration: a field this port cannot **read** is not restored either, so the pair
    #: stays symmetric instead of putting back a value nobody measured.
    SETTINGS_ABSENT = (
        "Prefs.usePointerCursor", "IJ.hideProcessStackDialog",
        "FloatBlitter.divideByZeroValue", "Prefs.weightedColor",
        "ColorProcessor.getWeightingFactors", "Prefs.interpolateScaledImages",
        "Prefs.open100Percent", "Prefs.blackCanvas", "Prefs.useJFileChooser",
        "IJ.debugMode", "Toolbar.getForegroundColor", "Toolbar.getBackgroundColor",
        "Prefs.pointAutoMeasure", "Prefs.requireControlKey", "Prefs.useInvertingLut",
        "Prefs.autoContrast", "Prefs.subPixelResolution")

    def _settings_pairs(self):
        """The saved/restored fields this port has, as `(field, read, write)` and in ij1's
        own order.

        **A method and not a constant** because `analyzer` imports this package's modules at
        its top, so the accessors cannot be bound at class-definition time.

        **Seventeen of ij1's thirty-four statics have no counterpart here** and are named in
        `SETTINGS_ABSENT` rather than invented: eleven are `Prefs` flags that are not fields
        of `ij1/prefs.py`, `ij.plugin.frame.Toolbar`'s two colours are module *constants*
        here with no setter (`toolbar.py:271-276` says why), and
        `ColorProcessor.getWeightingFactors` is the half of a built pair this port does not
        have — `set_weighting_factors` exists and the reader does not, so saving the weights
        is impossible and restoring them would write a value nobody measured.

        What is here is every statement of the pair that **can** round-trip, and it includes
        the two the macro language's own callers care about: `Analyzer.getMeasurements` is
        what makes `setOption("Stack position", true)` temporary, and `Analyzer.getPrecision`
        is what makes a macro's `run("Set Measurements...")` temporary.
        """
        from pyfiji.ij1 import (analyzer, file_saver, image_converter, line, plot_window,
                                prefs, roi)

        return (
            # field                 read                          write
            ("jpegQuality", file_saver.get_jpeg_quality,           # :2918
             file_saver.set_jpeg_quality),                         # :2957
            ("saveLineWidth", line.get_width, line.set_width),     # :2919, :2958
            ("doScaling", image_converter.get_do_scaling,          # :2920
             image_converter.set_do_scaling),                      # :2959
            ("roiColor", roi.get_color, roi.set_color),            # :2931, :2972
            ("measurements", analyzer.get_measurements,            # :2935
             analyzer.set_measurements),                           # :2973
            ("decimalPlaces", analyzer.get_precision,              # :2936
             analyzer.set_precision),                              # :2974
            ("blackBackground", prefs.black_background,            # :2937
             prefs.set_black_background),                          # :2977
            ("pasteMode", roi.get_current_paste_mode,              # :2939
             roi.set_paste_mode),                                  # :2979
            ("plotWidth", lambda: plot_window.plot_width,          # :2940
             lambda v: setattr(plot_window, "plot_width", v)),     # :2980
            ("plotHeight", lambda: plot_window.plot_height,        # :2941
             lambda v: setattr(plot_window, "plot_height", v)),    # :2981
            ("plotFontSize", plot_window.get_default_font_size,    # :2942
             plot_window.set_default_font_size),                   # :2982
            ("plotInterpolate", lambda: plot_window.interpolate,   # :2943
             lambda v: setattr(plot_window, "interpolate", v)),    # :2983
            ("plotNoGridLines", lambda: plot_window.no_grid_lines,     # :2944
             lambda v: setattr(plot_window, "no_grid_lines", v)),      # :2984
            ("plotNoTicks", lambda: plot_window.no_ticks,          # :2945
             lambda v: setattr(plot_window, "no_ticks", v)),       # :2985
            ("profileVerticalProfile", lambda: prefs.vertical_profile,    # :2946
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

    #: `setOption`'s chain (`:4715-4803`) is **ordered**, and the order is load-bearing:
    #: `"show all"` is a `startsWith`, `"showrowindexes"` an `equals` and `"show"` a
    #: `startsWith`, so the three are prefixes of each other and only ij1's sequence sends
    #: each string to the right arm. Collecting the absent arms into a table checked *after*
    #: the built ones would quietly route `setOption("show all")` to `Analyzer.setOption`.
    #: So the absent arms raise **in place** below, and this tuple is the declaration of
    #: which they are rather than the mechanism that refuses them.
    #:
    #: **Twenty-eight strings for twenty-seven arms**, because `:4758` is
    #: `startsWith("wand") || indexOf("points")!=-1` — one arm a macro can reach by two
    #: different words. The chain has **forty-one** arms in all and this port takes fourteen.
    OPTIONS_ABSENT = (
        "disablepopupmenu", "show all", "debugmode", "openusingplugins", "queuemacros",
        "showrowindexes", "show", "bicubic", "wand", "points",
        "jfilechooser", "auto", "antialiasedtext", "savebatchoutput", "converttomicrons",
        "supportmacroundo", "inverty", "scaleconversions", "copyhead", "waitforcompletion",
        "interpolatelines", "flipfitsimages", "monospaced", "fullrange", "opengrayscale",
        "calibrate", "mousewheel", "setijmenubar")

    def _refuse_option(self, arm: str, what: str):
        """One `setOption` arm this port cannot take, named by the string that reached it."""
        raise NotTranscribed(
            f"setOption(\"{arm}\") (Functions.java:4715-4803) sets {what}, which PyFiji "
            f"does not have. Functions.OPTIONS_ABSENT is the whole list; the arms this "
            f"port takes are 'changes', 'disableundo', 'black', 'display lab', 'limit to', "
            f"'add to', 'area', 'mean', 'perim', 'stack position', 'std', 'loop' and "
            f"'expandablearrays'")

    def set_option(self) -> None:
        """`setOption`, `:4704-4804` — **a `String` switch with fourteen built arms here.**

        The second argument is optional and defaults to `true` (`:4706-4712`), and it is a
        *boolean* expression checked by `interp.checkBoolean`, so `setOption("x", 2)` is an
        error rather than a truthy value. `:4714` lowercases with `Locale.US`, which is why
        `macros/MeasureStack.txt:10`'s `"Stack position"` reaches the `"stack position"`
        arm at `:4747`.

        See `OPTIONS_ABSENT` for why the unbuilt arms raise in place instead of being
        looked up in a table.
        """
        from pyfiji.ij1 import analyzer, calibration, measurements, prefs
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
            self._refuse_option(arg1, "ImageCanvas.disablePopupMenu")
        elif arg1.startswith("show all"):                         # :4718-4721
            self._refuse_option(arg1, "RoiManager.runCommand('show all')")
        elif arg1 == "changes":                                   # :4722-4723
            self.get_image().changes = state
        elif arg1 == "debugmode":                                 # :4724-4725
            self._refuse_option(arg1, "IJ.setDebugMode")
        elif arg1 == "openusingplugins":                          # :4726-4727
            self._refuse_option(arg1, "Opener.setOpenUsingPlugins")
        elif arg1 == "queuemacros":                               # :4728-4729
            self._refuse_option(arg1, "Program.queueCommands")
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
            self._refuse_option(arg1, "ResultsTable.showRowIndexes")
        elif arg1.startswith("show"):                             # :4754-4755
            # Below `showrowindexes` and `show all`, which are prefixes of each other.
            self._refuse_option(arg1, "Analyzer.setOption's own string switch")
        elif arg1.startswith("bicubic"):                          # :4756-4757
            self._refuse_option(arg1, "ImageProcessor.setUseBicubic")
        elif arg1.startswith("wand") or "points" in arg1:         # :4758-4759
            self._refuse_option(arg1, "Wand.setAllPoints")
        elif arg1.startswith("expandablearrays"):                 # :4760-4761
            self.expandableArrays = state
        elif arg1.startswith("loop"):                             # :4762-4763
            calibration.set_loop_back_and_forth(state)
        elif arg1.startswith("jfilechooser"):                     # :4764-4765
            self._refuse_option(arg1, "Prefs.useJFileChooser")
        elif arg1.startswith("auto"):                             # :4766-4767
            self._refuse_option(arg1, "Prefs.autoContrast")
        elif arg1 == "antialiasedtext":                           # :4768-4769
            self._refuse_option(arg1, "TextRoi.setAntialiasedText")
        elif arg1 == "savebatchoutput":                           # :4770-4771
            self._refuse_option(arg1, "BatchProcessor.saveOutput")
        elif arg1.startswith("converttomicrons"):                 # :4772-4773
            self._refuse_option(arg1, "Prefs.convertToMicrons")
        elif arg1.startswith("supportmacroundo"):                 # :4774-4775
            self._refuse_option(arg1, "Prefs.supportMacroUndo")
        elif arg1 == "inverty":                                   # :4776-4777
            self._refuse_option(arg1, "Calibration.setInvertY")
        elif arg1 == "scaleconversions":                          # :4778-4780
            self._refuse_option(arg1, "Prefs.calibrateConversions")
        elif arg1.startswith("copyhead"):                         # :4781-4782
            self._refuse_option(arg1, "Prefs.copyColumnHeaders")
        elif arg1 == "waitforcompletion":                         # :4783-4784
            self._refuse_option(arg1, "Functions.waitForCompletion")
        elif arg1 == "interpolatelines":                          # :4785-4786
            self._refuse_option(arg1, "PlotWindow.interpolate")
        elif arg1 == "flipfitsimages":                            # :4787-4788
            self._refuse_option(arg1, "FITS_Reader.flipImages")
        elif arg1.startswith("monospaced"):                       # :4789-4790
            self._refuse_option(arg1, "TextWindow.setMonospaced")
        elif arg1.startswith("fullrange"):                        # :4791-4792
            self._refuse_option(arg1, "Prefs.fullRange16bitInversions")
        elif arg1.startswith("opengrayscale"):                    # :4793-4794
            self._refuse_option(arg1, "Prefs.openGrayscaleJpegsAsRGB")
        elif arg1.startswith("calibrate"):                        # :4795-4797
            self._refuse_option(arg1, "Prefs.calibrateConversions")
        elif arg1.startswith("mousewheel"):                       # :4798-4799
            self._refuse_option(arg1, "Prefs.mouseWheelStackScrolling")
        elif arg1.startswith("setijmenubar"):                     # :4800-4801
            self._refuse_option(arg1, "Prefs.setIJMenuBar")
        else:                                                     # :4802-4803
            self.interp.error("Invalid option")

    #: `doDialog`'s members this slice answers (`:4007`, `:4086`, `:4110`, `:4141`, `:4154`,
    #: `:4157`), in ij1's own order — `macros/MeasureStack.txt:29-39`'s six and no more.
    DIALOG_MEMBERS = ("create", "addCheckbox", "addChoice", "show", "getCheckbox",
                      "getChoice")

    #: The other twenty-two, as data, for `STACK_MEMBERS_ABSENT`'s reason: a member ij1 has
    #: and this port does not must not read as *there is no such thing*.
    DIALOG_MEMBERS_ABSENT = (
        "createNonBlocking", "addString", "addDirectory", "addImageChoice", "addFile",
        "addNumber", "addSlider", "addCheckboxGroup", "addRadioButtonGroup", "addMessage",
        "addHelp", "setInsets", "addImage", "addToSameRow", "enableYesNoCancel",
        "setLocation", "getLocation", "getString", "getNumber", "getImageChoice",
        "getRadioButton", "getYesNoCancel")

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
                return None
            if name == "createNonBlocking":                       # :4010-4012
                raise NotTranscribed(
                    "Dialog.createNonBlocking builds an ij.gui.NonBlockingGenericDialog "
                    "(Functions.java:4011), a modeless dialog that runs the macro on "
                    "while it is open; PyFiji has ij.gui.GenericDialog alone")
            if self.gd is None:                                   # :4014-4016
                self.interp.error("No dialog created with Dialog.create()")
                return None
            if name == "addCheckbox":                             # :4086-4087
                self.gd.add_checkbox(self.get_first_string(), self.get_last_arg() == 1)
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
            elif name == "getCheckbox":                           # :4154-4156
                self.interp.get_parens()
                return "1" if self.gd.get_next_boolean() else "0"
            elif name == "getChoice":                             # :4157-4159
                self.interp.get_parens()
                return self.gd.get_next_choice()
            elif name in Functions.DIALOG_MEMBERS_ABSENT:         # :4010-4175
                raise NotTranscribed(
                    f"Dialog.{name} is one of the twenty-two members of Functions.doDialog "
                    f"(Functions.java:4010-4175) this port does not have -- the field "
                    f"builders, the layout calls and the four other getters. The six in "
                    f"Functions.DIALOG_MEMBERS are built")
            else:
                self.interp.error(f"Unrecognized Dialog function {name}")   # :4176
        except IndexError:                                        # :4177-4178
            self.interp.error("Dialog error")
        return None

    #: `doTable`'s members this slice answers (`:7232`, `:7262`, `:7264`, `:7248`).
    TABLE_MEMBERS = ("size", "title", "headings", "update")

    #: The other twenty-nine, as data — twenty-seven matched exactly and two by prefix.
    #: `setColumn` is the one `macros/MeasureStack.txt:21`
    #: can reach, and it is here rather than above because `ResultsTable.setColumn` is a
    #: named absence of `ij1/results_table.py` (`results_table.py:146`) — the member is
    #: refused by the name of the method it wants, not stubbed.
    TABLE_MEMBERS_ABSENT = (
        "create", "get", "getColumn", "columnExists", "getString", "set", "setColumn",
        "reset", "applyMacro", "deleteRows", "deleteColumn", "renameColumn", "save",
        "open", "allHeadings", "showRowNumbers", "showRowIndexes",
        "sort", "hideRowNumbers", "rename", "getSelectionStart",
        "getSelectionEnd", "setSelection", "setLocAndSize", "setLocationAndSize",
        "showHistogramTable", "list")

    #: The two arms of `doTable` that are `startsWith` and not `equals` (`:7272`, `:7282`),
    #: so `Table.saveColumnHeaders` and `Table.saveColumnHeader` are the same member and both
    #: have to refuse by name rather than fall to `Unrecognized function name`. Separate from
    #: the tuple above because the *test* that grades these declarations against
    #: `Functions.java` greps for the literal ij1 writes, and ij1 writes the prefix.
    TABLE_PREFIXES_ABSENT = ("saveColumnHeader", "showArray")

    def do_table(self) -> Variable | None:
        """`doTable`, `:7222-7296` — `Table.<member>`, over a `ResultsTable` found by title.

        **Four members, and all four are reads of `getResultsTable`** (`:7626-7635`), which
        is where the title-less form resolves: a `null` title becomes `"Results"` and a
        `"Results"` with no window is `Analyzer.getResultsTable()`, the process-wide
        accumulator. So `Table.size` with no argument is the number of measurements taken,
        which is what `macros/MeasureStack.txt:18` asks it for.

        `getRT`'s front-window arm (`:7637-7660`) is **not** transcribed and the member that
        would show it is not built: it walks `WindowManager.getFrontWindow()` for a
        `TextWindow` and asks it for its table, which this port's text windows do not carry
        (`ij1/text_window.py` is the panel and `ui/text_window.py` the widget, and the
        `ResultsTable` behind a non-Results table window is held by neither). Every member
        here passes `None`, so the arm that would answer is the `"Results"` one in every
        case a built member can produce — stated rather than silently skipped.
        """
        self.interp.get_token()                                   # :7223
        if self.interp.token != ord('.'):
            self.interp.error("'.' expected")
        self.interp.get_token()                                   # :7226
        if self.interp.token not in (mc.WORD, mc.NUMERIC_FUNCTION, mc.PREDEFINED_FUNCTION,
                                     mc.STRING_FUNCTION):         # :7227-7228
            self.interp.error("Function name expected: ")
        name = self.interp.tokenString                            # :7229
        if name == "size":                                        # :7231-7232
            return Variable(0, float(self._results_table(self.get_title_arg()).size()),
                            None)
        if name == "title":                                       # :7261-7262
            return Variable(0, 0.0, self._results_table(self.get_title_arg()).get_title())
        if name == "headings":                                    # :7263-7264
            return Variable(
                0, 0.0, self._results_table(self.get_title_arg()).get_column_headings())
        if name == "update":                                      # :7247-7248
            return self._update_table()
        if (name in Functions.TABLE_MEMBERS_ABSENT                # :7233-7294
                or name.startswith(Functions.TABLE_PREFIXES_ABSENT)):
            raise NotTranscribed(
                f"Table.{name} is one of the twenty-nine members of Functions.doTable "
                f"(Functions.java:7231-7294) this port does not have. setColumn wants "
                f"ResultsTable.setColumn, which results_table.py's docstring names absent; "
                f"the rest want the table's editing, sorting and window API. The four in "
                f"Functions.TABLE_MEMBERS are built")
        self.interp.error("Unrecognized function name")           # :7296
        return None

    def _update_table(self) -> None:
        """`updateTable`, `:7401-7408`.

        `unUpdatedTable` and `resultsPending` are two of the eight fields
        `Interpreter.finishUp` tears down and are named absent in this module's docstring,
        so what is left is the `show` — which is the whole observable: `Table.update` is how
        a macro makes a window catch up with rows it wrote behind the window's back.
        """
        rt = self._results_table(self.get_title_arg())            # :7402-7403
        rt.show(rt.get_title())                                   # :7404
        return None

    def _results_table(self, title):
        """`getResultsTable(String)`, `:7626-7635`, with `getRT`'s front-window arm absent —
        see `do_table`."""
        from pyfiji.ij1 import analyzer

        rt = None                                                 # :7627, getRT
        if title is None:                                         # :7628
            title = "Results"
        if rt is None and title == "Results":                     # :7629-7630
            rt = analyzer.get_results_table()
        if rt is None:                                            # :7631-7632
            self.interp.error(f'"{title}" table not found')
        return rt                                                 # :7634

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
        from pyfiji.ij1 import variable as variable_module

        self.interp.get_token()
        if (self.interp.token == mc.VARIABLE_FUNCTION
                and self.pgm.table[self.interp.tokenAddress].type == mc.TABLE):
            raise NotTranscribed(
                "an array argument spelled as a Table member reaches Functions.doTable "
                "(Functions.java:618-624), the ij.measure.ResultsTable half of the macro "
                "language, which this port does not have")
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
        if a is None:                                             # :646-647
            self.interp.error("Array expected")
            a = []
        return list(a)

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
