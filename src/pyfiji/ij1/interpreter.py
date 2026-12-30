"""TRANSCRIPTION — ij/macro/Interpreter.java, the macro language's recursive-descent core.

2,537 lines in ij1; about half of them are here, and the half that is not is named below.
What is built is **the language**: the statement forms, the expression grammar, the stack
of `Variable`s, user functions and arrays. What is not is everything the language does to
*ImageJ* — the debugger, batch mode's image table, the error dialog and the abort protocol.

`eval` WAS IN THAT LIST AND THE ELEVEN STATEMENTS IT NEEDED WERE ALREADY HERE
==============================================================================
#578 filed `eval(String)` under `NOT TRANSCRIBED` and transcribed **five arms that only
`evaluating` reaches** in the same commit — `log:366-367`, `doAssignment:840`,
`doStatement:343-345`, `toString:1566` and `error:1372` — so the flag had readers and no
writer for 29 tickets. [#607](https://github.com/aseeber/PyFiji/issues/607) built the
writer, which is `eval` and `reuseSymbolTable` and nothing else; every behaviour under it
was already in this file. That is what a named absence is supposed to look like from the
far side, and it is the reason the payment is small enough to read in one screen.

The flag is **not** cosmetic. With it set, `v=round(0.5)` answers `"1.0"` — Java's own
`Double.toString` — where the same statement in a macro prints `1`, because `toString:1566`
takes the other arm. `docs/wayfinder/macro-reference.tsv`'s `d` field is that rendering,
measured off a running ij1 for 132 expressions, and `tests/test_interactive_interpreter.py`
grades `eval` against every one of them that needs no pre-bound variable.

THE PRECEDENCE TABLE IS NOT C'S, AND ONE ROW OF IT IS THE SURPRISE
===================================================================
`getExpression:1582-1597` takes `+` and `-`; `getTerm:1599-1618` takes `*`, `/`, `%`, **and
`&`, `|`, `^`, `<<`, `>>`**. So the five bitwise operators bind at *multiplicative*
precedence, where every C-family language puts them below comparison. `v=1+2&3` is
`1+(2&3)` and answers 3; a reader who assumed C answers 0. `docs/wayfinder/macro-reference.tsv`'s
`prec_and` and `prec_shift` rows are that, measured.

Above those sit `getBooleanExpression:1157-1205` (the six comparisons, non-associative) and
`getLogicalExpression:1140-1155` (`&&` and `||`, **right**-associative and evaluated
eagerly — both sides always run, `checkBoolean` refuses anything that is not 0 or 1, and
the combination is `(int)v1 & (int)v2`). There is no ternary and no comma operator.

AND THE ASSIGNMENT OPERATORS ARE NOT IN THE EXPRESSION GRAMMAR TWICE
=====================================================================
`getAssignmentExpression:1275-1301` is the entry point for a `for`'s clauses and for a
statement's right-hand side, and it decides by **look-ahead on two tokens** whether it is
looking at `name =` and not by parsing. `v=w=3` works because the right side recurses into
the same method; `(v=3)` does not, because `getFactor`'s `(` arm goes to
`getLogicalExpression` and never to this one.

A STATEMENT'S TYPE IS DECIDED BY LOOKING AHEAD, NOT BY EVALUATING
==================================================================
`getExpressionType:844-915` reads `code[pc+2]` — the token after the `=` — and answers
string, array, user function or number, which is what sends an assignment to one of five
different methods. For a bare `WORD` it has to **look the variable up**, so the type of an
assignment can depend on what a variable held on the previous pass. That is why
`ImageMath.applyMacro` can bind `v` to a number 65,536 times and get the same statement
parsed the same way each time, and why a macro that made `v` a string once would then parse
the assignment differently.

WHAT IS NOT HERE

NOT TRANSCRIBED
---------------
* ~~**`eval(String)`** (`:114-132`) and `reuseSymbolTable` (`:134-142`)~~ — **both built by
  [#607](https://github.com/aseeber/PyFiji/issues/607)**, which needed them for
  `Plugins ▸ Macros ▸ Interactive Interpreter...`. The entry read *"the `eval()` built-in
  and the Macro Interpreter window. `reuseSymbolTable` replaces `Program.systemTable`, so
  building `eval` means making `program.system_table` a cache again"* — and the last clause
  was a correct prediction: `program.set_system_table` and `program.reset_system_table` are
  what that sentence asked for. The **`eval()` built-in** is still absent, because
  `functions.py` has no `EVAL` case; what arrived is the method the built-in would call.
* **`runMacro(Program,int,String)`** (`:175-192`) —
  the entry point for a named macro inside a macro *set*. Ends in
  `Recorder.recordInMacros` bookkeeping. (`runBatchMacro` at `:195-204` is built.)
* ~~**`Debugger`, `debugMode`** (`:56-57`, `:271-274`)~~ — wired via `ij1/debugger.py`
  (`MacroDebugger`) and `Interpreter.set_debugger` / `set_debug_mode`. (`showDebugFunctions`,
  `inspectStkIndex` at `:58`, `:68` remain unbuilt.)
* **`showError`, `updateDebugWindow`, `markChanges`** (`:1410-1475`) — the
  `GenericDialog` an error puts up and the *Debug* `TextWindow` behind its checkbox. The
  **error itself is built**: `error()` raises `MacroError` where ij1 shows that dialog and
  then throws `RuntimeException(Macro.MACRO_CANCELED)`, so the macro stops either way and
  what is absent is the two windows.
* **`abort()`, `abortMacro`, `abortPrevious`, `abortAllMacroThreads` and `shutdown`**
  (`:2102-2157`) — the Escape-key protocol, which needs a second thread to abort from.
* ~~**`batchMode`, `imageTable`, `imageActivations`, `addBatchModeImage`** — the image
  table a `setBatchMode(true)` macro accumulates ... both are built as the **flag** alone,
  because every reader of the table is a built-in this port does not have.~~ — **built by
  [#612](https://github.com/aseeber/PyFiji/issues/612)**, which built the reader: the
  `setBatchMode` built-in. The clause gave its own expiry condition and it expired exactly
  as written. What the ticket also found is that the flag had been built **twice** —
  `Interpreter.batchMode` here and `macro.batch_mode` there — for one ij1 static, with the
  writes going to the copy `ImagePlus.show` does not read. The storage is now
  `macro.batch_mode` alone and this class holds the two tables, which is where ij1
  declares them.
* **`Functions.updateDisplay`'s caller in `finishUp`, `func.writer`, `func.roiManager`,
  `func.resultsPending`, `func.unUpdatedTable` and `rgbWeights`** (`:2064-2099`) — five
  of `finishUp`'s eight statements, each one a built-in's cleanup.
* **`getArgument()`/`argument`** is carried as a field because `run(String,String)` sets it,
  and **`getArgument` the built-in** is not built.

[#578](https://github.com/aseeber/PyFiji/issues/578). Findings in
`docs/wayfinder/macro-language.md`; graded by `tools/macro_survey.py --compare` against
ij1's own answers for 132 expressions, 22 string cases and 8 programs.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import java_math, macro_constants as mc, variable as variable_module
from pyfiji.ij1.macro_exception import MacroException, ReturnException
from pyfiji.ij1.tokenizer import Tokenizer
from pyfiji.ij1.variable import Variable

#: `:19-20`.
STACK_SIZE = 1000
MAX_ARGS = 20

#: Re-exported so a caller that already imports the interpreter does not have to know the
#: arithmetic lives one module over. `java_math.double_string` is the definition.
java_double_string = java_math.double_string
java_cast_int = java_math.cast_int

_LPAREN = ord('(')
_RPAREN = ord(')')
_LBRACE = ord('{')
_RBRACE = ord('}')
_LBRACKET = ord('[')
_RBRACKET = ord(']')
_SEMI = ord(';')
_COMMA = ord(',')
_DOT = ord('.')
_ASSIGN = ord('=')
_PLUS = ord('+')
_MINUS = ord('-')
_STAR = ord('*')
_SLASH = ord('/')
_PERCENT = ord('%')
_AMP = ord('&')
_PIPE = ord('|')
_CARET = ord('^')
_BANG = ord('!')
_TILDE = ord('~')

_TOK_MASK = mc.TOK_MASK
_TOK_SHIFT = mc.TOK_SHIFT
_EOF = mc.EOF
_WORD = mc.WORD
_NUMBER = mc.NUMBER
_STRING_CONSTANT = mc.STRING_CONSTANT
_STRING_FUNCTION = mc.STRING_FUNCTION
_VARIABLE_FUNCTION = mc.VARIABLE_FUNCTION
_NUMERIC_FUNCTION = mc.NUMERIC_FUNCTION
_ARRAY_FUNCTION = mc.ARRAY_FUNCTION
_USER_FUNCTION = mc.USER_FUNCTION
_PREDEFINED_FUNCTION = mc.PREDEFINED_FUNCTION
_PLUS_PLUS = mc.PLUS_PLUS
_MINUS_MINUS = mc.MINUS_MINUS
_EQ = mc.EQ
_NEQ = mc.NEQ
_GT = mc.GT
_GTE = mc.GTE
_LT = mc.LT
_LTE = mc.LTE
_LOGICAL_AND = mc.LOGICAL_AND
_LOGICAL_OR = mc.LOGICAL_OR
_SHIFT_RIGHT = mc.SHIFT_RIGHT
_SHIFT_LEFT = mc.SHIFT_LEFT
_VAL_VALUE = variable_module.VALUE
_VAL_ARRAY = variable_module.ARRAY
_VAL_STRING = variable_module.STRING
_TERM_OPS = frozenset((_STAR, _SLASH, _PERCENT, _AMP, _PIPE, _CARET, _SHIFT_RIGHT, _SHIFT_LEFT))
_ASSIGN_OPS = frozenset((_ASSIGN, mc.PLUS_EQUAL, mc.MINUS_EQUAL, mc.MUL_EQUAL, mc.DIV_EQUAL))


def _sync_var_maps(interp: Interpreter) -> None:
    """Rebuild O(1) scope-aware stack indices whenever stack boundaries shift."""
    vm: dict[int, Variable] = {}
    lm: dict[int, Variable] = {}
    stk = interp.stack
    tos = interp.topOfStack
    tog = interp.topOfGlobals
    sol = interp.startOfLocals
    if stk is not None and tos >= 0:
        for i in range(tos + 1):
            v = stk[i]
            vm[v.symTabIndex] = v
        if tog >= 0:
            hi_g = tog if tog <= tos else tos
            for i in range(hi_g + 1):
                v = stk[i]
                lm[v.symTabIndex] = v
        if sol <= tos:
            lo_l = sol if sol >= 0 else 0
            for i in range(lo_l, tos + 1):
                v = stk[i]
                lm[v.symTabIndex] = v
    interp._var_map = vm
    interp._local_map = lm
    interp._idx_tos = tos
    interp._idx_sol = sol
    interp._idx_tog = tog


class MacroCanceled(RuntimeError):
    """`RuntimeException(Macro.MACRO_CANCELED)` — **the throw, without an error behind it.**

    ij1 throws this from three places and catches it in one: `Interpreter.error:1402` after
    its dialog, `Functions.exit:2875` after `finishUp`, and `Functions.doDialog:4146` when a
    `Dialog.show()` is cancelled. `Macro_Runner.runMacro:172-175` catches `RuntimeException`
    and tests `getMessage()` against the string, so all three arrive at the same `catch` by
    **message**.

    This port catches them by **type** instead, which is why `MacroError` below is a
    subclass of this rather than a sibling: ij1 has three throws and one catch, and so does
    PyFiji. The message is still `Macro.MACRO_CANCELED`, so a caller that does ask by string
    — `ij.error`'s own test does — still agrees.

    [#596](https://github.com/aseeber/PyFiji/issues/596) split this out of `MacroError`,
    which until then was the only way a macro could stop.
    """

    def __init__(self):
        from pyfiji.ij1 import macro

        super().__init__(macro.MACRO_CANCELED)


class MacroError(MacroCanceled):
    """What `Interpreter.error` raises where ij1 shows a dialog and throws.

    `Interpreter.error:1395-1403` builds the message as
    `"<message> in line <n>\\n<called from>\\n<the line>"`, shows it in a `GenericDialog`
    and then throws `RuntimeException(Macro.MACRO_CANCELED)`. The dialog is a named absence
    in this module's docstring; the message is assembled here and carried on the exception,
    so a caller sees everything ij1 would have displayed.

    `macro.MACRO_CANCELED` is this exception's `str()` for the same reason
    `ij.error` uses it: a caller that catches ij1's abort by message still catches this.
    """

    def __init__(self, message: str, line_number: int, line: str, call_stack=()):
        super().__init__()
        self.message = message
        self.line_number = line_number
        self.line = line
        self.call_stack = tuple(call_stack)

    def detail(self) -> str:
        """The string `:1395` hands to `showError`."""
        called_from = "".join(f"\t\t(called from line {n})\n" for n in self.call_stack)
        return f"{self.message} in line {self.line_number}\n{called_from} \n{self.line}"


class Interpreter:
    """`:17-2537`."""

    #: `:40` — `static volatile Interpreter instance`. A class attribute here for the same
    #: reason it is static there: `Interpreter.getInstance()` is how the rest of ij1 asks
    #: whether a macro is running, and `plot.py`/`histogram_plot.py` already read a
    #: `batch_mode` flag of the same shape.
    instance: Interpreter | None = None
    #: `:41`'s `public static boolean batchMode` is **`macro.batch_mode`**, not an attribute
    #: here. It was both until [#612](https://github.com/aseeber/PyFiji/issues/612): this
    #: class declared its own and `ImagePlus.show` read `macro`'s, so one ij1 static had two
    #: copies and the writes went to the one nobody read. See `macro.batch_mode`.

    def __init__(self):
        self.pc = -1
        self.token = 0
        self.tokenAddress = 0
        self.tokenValue = 0.0
        self.tokenString: str | None = None
        self.looseSyntax = True                                   # :27
        self.lineNumber = 0
        self.prefixValue = 0
        self.checkingType = False
        self.stack: list[Variable | None] | None = None
        self.topOfStack = -1
        self.topOfGlobals = -1
        self.startOfLocals = 0
        self._var_map: dict[int, Variable] = {}
        self._local_map: dict[int, Variable] = {}
        self._idx_tos = -2
        self._idx_sol = -1
        self._idx_tog = -2
        self.done = False
        self.pgm = None
        self.func = None
        self.inFunction = False
        self.macroName: str | None = None
        self.argument: str | None = None
        self.returnValue: str | None = None
        self.calledMacro = False
        self.batch_macro = False                                  # :45
        self.batch_macro_image = None                             # :46
        self.inPrint = False
        #: `:29` — **written once in all of 1.54p and read nowhere.**
        #: `Functions.showStatus:2896` is the only assignment and `grep -rn statusUpdated
        #: build/ij1src/ImageJ-1.54p/ij/` finds no other mention, so the field is dead in
        #: ij1 itself. Carried anyway, because the assignment is a statement of a built-in
        #: this port transcribes and deleting it would make `show_status` shorter than
        #: `Functions.showStatus` for a reason that is about ij1's maintenance rather than
        #: about the language. [#604](https://github.com/aseeber/PyFiji/issues/604).
        self.statusUpdated = False                                # :29
        #: `:30` — the live twin of the one above: `Functions.showProgress:2911` sets it
        #: and `finishUp:2080-2081` reads it to erase the bar a macro left on screen.
        self.showingProgress = False                              # :30
        self.wasErrorFlag = False                                 # :60 `wasError`
        self.inLoop = False
        self.loopDepth = 0
        self.evaluating = False
        self.errorCount = 0
        self.ignoreErrors = False
        self.errorMessage: str | None = None
        self.evalOutput: str | None = None
        self.callStack: list[int] | None = None
        self.callDepth = 0
        self.returnException: ReturnException | None = None       # :527
        self.debugger = None                                      # :56
        self.debug_mode: int = 0                                  # :57, Debugger.NOT_DEBUGGING

    # -- entry points, `:80-232` ---------------------------------------------------------

    def run(self, macro):
        """`run(String)` `:80-93` and `run(int)` `:167-172`; `run_with_argument` is the third.

        **No `argument=None` parameter**, deliberately: a caller mirroring ij1 would write
        `interp.run(code, None)` and get the one-argument overload with `self.argument`
        silently unset, which is the shape `run_with_argument`'s docstring is about. A
        `TypeError` is the better answer.

        Three Java overloads whose signatures Python cannot keep apart by arity alone, so
        the **type** of the first argument is which: an `int` is the program-counter form
        and a `str` is the source form. `ImageMath.applyMacro` calls two of the three —
        `interp.run(code, null)` once and `interp.run(PCStart)` per pixel — and the pair is
        the whole of how a macro is re-entered without being re-tokenized.

        `run(String,String)` sets `calledMacro`, which `run(Program):150-153` and
        `finishUp:2069` both read: a called macro leaves `batchMode` and the static
        `instance` for its caller to clear, and a top-level one clears them itself.
        `additionalFunctions` (`:81-86`) is `MacroInstaller`'s and is a named absence.
        """
        from pyfiji.ij1.ij import IJ

        if isinstance(macro, int):
            # `:167-172` — **`topOfStack = topOfGlobals`**, which is what discards every
            # local the previous pass left and is why re-entering at `PCStart` is cheap.
            self.topOfStack = self.topOfGlobals
            self.done = False
            self.pc = macro - 1
            self.do_statements()
            return None
        IJ.reset_escape()                                         # :87
        pgm = Tokenizer().tokenize(macro)                         # :88-89
        if pgm.hasVars and pgm.hasFunctions:                      # :90-91
            self.save_globals2(pgm)
        self.run_program(pgm)
        return None

    def run_with_argument(self, macro: str, argument: str | None) -> str | None:
        """`run(String macro, String arg)`, `:100-109` — **spelled apart from `run`.**

        ij1 tells this overload from `run(String)` by arity and Python cannot, because
        `null` is a legal second argument and `ImageMath.applyMacro:251` is literally
        `interp.run(code, null)`. So `argument is not None` would be the wrong fork and
        a separate name is the only unambiguous one.

        `IJ.getInstance()==null` at `:103` asks *is there an ImageJ window*, and this port
        answers it the way every other module does — `image_plus.show_listener` is unset
        until `ui/main_window` installs one. What the answer decides here is only the
        `batchMode` **flag**, because the image table it gates was a named absence above
        until [#612](https://github.com/aseeber/PyFiji/issues/612) built it.

        **`:104` is `setBatchMode(true)` and not an assignment**, which is the one of
        ij1's five writes of this static that goes through the setter. It makes no
        difference here — the setter's extra statement only fires on `false` — and it is
        spelled as the setter anyway, because a reader comparing the five sites should
        find the same split ij1 has.
        """
        from pyfiji.ij1 import image_plus

        self.argument = argument
        self.calledMacro = True
        if image_plus.show_listener is None:                      # :103-104
            Interpreter.set_batch_mode(True)
        save_instance = Interpreter.instance
        self.run(macro)
        Interpreter.instance = save_instance
        return self.returnValue

    def run_batch_macro(self, macro_text: str, imp):
        """`runBatchMacro(String, ImagePlus)`, Interpreter.java:195-204."""
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        self.calledMacro = True                                   # :196
        self.batch_macro = True                                   # :197
        Interpreter.set_batch_mode(True)                          # :198
        Interpreter.add_batch_mode_image(imp)                     # :199
        if imp is not None and WindowManager.temp_current_image is None:
            WindowManager.set_temp_current_image(imp)
        self.batch_macro_image = None                             # :200
        self.run(macro_text)                                      # :201
        IJ.show_status("")                                        # :202
        return self.batch_macro_image                             # :203

    def eval(self, code: str) -> str | None:
        """`eval(String)`, `:114-132` — **the only entry point that returns what a statement printed.**

        `run` and `run_with_argument` answer nothing a caller can read: a macro's output goes
        to the Log window, to the status bar or to an image. This one sets `evaluating`, and
        that flag re-points five statements of this class at a string field instead:

            :366-367   log(s)                  -> evalOutput = s, where IJ.log(s) would be
            :840       doAssignment's default  -> log(""+value) for an assignment that
                                                  would otherwise print nothing at all
            :343-345   doStatement's default   -> a bare `PI` is logged rather than refused
            :1566      toString(double)        -> ""+x, Java's own rendering, where a macro
                                                  gets IJ.d2s(x,4,9) with its zeros trimmed
            :1372      error(String)           -> `instance` is left alone, because the
                                                  caller is still holding this interpreter

        All five were transcribed at [#578](https://github.com/aseeber/PyFiji/issues/578)
        with no way to reach any of them, which is why building this is eleven statements
        and not a subsystem: the arms were waiting and the door was not.

        **`ignoreErrors` makes an error a return value.** `error:1359` sets `errorMessage`
        and returns before anything else happens, so a bad line comes back as the message
        ij1 would have put in a dialog and the window prints it where it would have printed
        an answer. `:128-131` prefers `errorMessage` over `evalOutput`, so a statement that
        printed *and then* failed reports the failure.

        **`calledMacro = true` is not bookkeeping.** `run_program:150-153` reads it to decide
        whether to clear `batchMode`, and `finish_up:2069` reads it to decide whether to drop
        the static `instance`; setting it is what lets an `eval` run inside a macro without
        tearing down the macro's own state. The `instance` save-and-restore around the call
        is the other half of the same care.

        Returns `None` when the statement printed nothing — `IJ.run("Invert")` is a whole
        statement with no value, and ij1's `evalOutput` stays null. `ui/editor.Editor.run_macro`
        is what that `None` means to: `:1215-1216` inserts the return only when it is not null.

        The one caller in this tree is that method; the `eval()` **built-in**
        (`Functions.java`'s `EVAL`) is a second caller ij1 has and this port does not.
        """
        save_instance = Interpreter.instance                      # :115
        if self.pgm is not None:                                  # :116
            self.reuse_symbol_table()                             # :117
        pgm = Tokenizer().tokenize(code)                          # :118-119
        if pgm.hasVars and pgm.hasFunctions:                      # :120-121
            self.save_globals2(pgm)
        self.evaluating = True                                    # :122
        self.evalOutput = None                                    # :123
        self.ignoreErrors = True                                  # :124
        self.calledMacro = True                                   # :125
        self.run_program(pgm)                                     # :126
        Interpreter.instance = save_instance                      # :127
        if self.errorMessage is not None:                         # :128-129
            return self.errorMessage
        return self.evalOutput                                    # :131

    def reuse_symbol_table(self) -> None:
        """`reuseSymbolTable()`, `:134-142` — **a cache replaced, and the only static this port grows.**

        `Program.systemTable` is the 226 built-in symbols every program starts with, and ij1
        builds it once per JVM. This method overwrites it with *this* program's whole table —
        built-ins **and** every user word the last `eval` tokenized — so after
        `eval("x=1"); eval("y=2")` the system table holds 227 entries and the next program's
        first user word lands one slot higher.

        That is observable, and `program.py`'s docstring has said so since
        [#578](https://github.com/aseeber/PyFiji/issues/578) wrote *"it is written down
        because a later `eval` would have to restore it"*. This is the later `eval`.
        `docs/wayfinder/macro-reference.tsv`'s `sysLoc` cell is 225 on all 29 cases, measured
        against an ij1 that had never evaluated anything, and it stays 225 here only while
        nothing calls this. `program.reset_system_table` is how a test puts it back, and the
        reason that function exists rather than a snapshot-and-restore in a fixture is #597's:
        **a Python process is this port's JVM**, so a static that grows in one test is still
        grown in the next one.

        **The guard is the caller's, not this method's.** `eval:116` is
        `if (pgm!=null) reuseSymbolTable()`, so a *first* `eval` on a fresh interpreter never
        reaches here and the table only grows from the second statement a window evaluates on.
        The `pgm==null` return at `:135-136` is ij1's belt-and-braces and is transcribed.
        """
        from pyfiji.ij1 import program

        if self.pgm is None:                                      # :135-136
            return
        table1 = self.pgm.get_symbol_table()                      # :137
        # `:138-141` — `new Symbol[pgm.stLoc+1]` and a copy loop. The slice is that loop;
        # `stLoc` is an index and not a length, which is why the bound is `+1`.
        table2 = list(table1[:self.pgm.stLoc + 1])                # :138-140
        program.set_system_table(table2)                          # :141

    def run_program(self, pgm) -> None:
        """`run(Program)`, `:145-164`."""
        self.pgm = pgm
        self.pc = -1
        self.callDepth = 0
        Interpreter.instance = self
        if not self.calledMacro:                                  # :150-153
            # `:151-152` is the flag **and** both tables, and the pair is spelled as a
            # plain assignment in ij1 rather than as `setBatchMode(false)` — which does
            # exactly these two things. Four of ij1's five writes are the long form and
            # one is the setter; see `run_with_argument`.
            from pyfiji.ij1 import macro as macro_module

            macro_module.batch_mode = False                       # :151
            Interpreter.imageTable = None                         # :152
            Interpreter.imageActivations = None
        self.push_globals()
        if self.func is None:
            from pyfiji.ij1.functions import Functions

            self.func = Functions(self, pgm)                      # :155-156
        else:
            self.func.pgm = pgm
        self.done = False
        self.errorMessage = None
        self.do_statements()
        self.finish_up()

    def save_globals2(self, pgm) -> None:
        """`:213-232` — a first pass that runs only the `var` declarations.

        Every other statement is skipped, so the globals exist before the program proper
        starts and `Program.save_globals` can snapshot them. `ImageMath.applyMacro`'s
        wrapper is written to reach this — `var v,x,y,z,w,h,d,a;` plus a dummy function is
        what makes `pgm.hasVars && pgm.hasFunctions` true at `:90` — and that is the whole
        reason the dummy function is there.
        """
        from pyfiji.ij1.functions import Functions

        self.pgm = pgm
        self.pc = -1
        Interpreter.instance = self
        self.func = Functions(self, pgm)
        while not self.done:
            self.get_token()
            if self.token == mc.VAR:
                self.do_var()
            elif self.token == mc.MACRO:
                self.skip_macro()
            elif self.token == mc.FUNCTION:
                self.skip_function()
        Interpreter.instance = None
        pgm.save_globals(self)
        self.pc = -1
        self.topOfStack = -1
        self.done = False

    # -- the token cursor, `:234-262` ----------------------------------------------------

    def get_token(self) -> None:
        """`:234-246`.

        `token<=127` returns with `tokenAddress`, `tokenString` and `tokenValue` **stale**,
        which is deliberate: a single-character token carries no symbol-table address, so
        reading one leaves the previous token's address in place. Several arms below rely
        on exactly that — `doArrayElementAssignment:929` looks up `tokenAddress` after the
        caller has already read past the name.
        """
        if self.done:
            return
        pc = self.pc + 1
        self.pc = pc
        pgm = self.pgm
        token = pgm.code[pc]
        if token <= 127:
            self.token = token
            return
        addr = token >> _TOK_SHIFT
        tok = token & _TOK_MASK
        self.tokenAddress = addr
        self.token = tok
        sym = pgm.table[addr]
        self.tokenString = sym.str
        self.tokenValue = sym.value
        if tok == _EOF:
            self.done = True

    def next_token(self) -> int:
        """`:248-250`."""
        return self.pgm.code[self.pc + 1] & _TOK_MASK

    def next_next_token(self) -> int:
        """`:252-254`."""
        return self.pgm.code[self.pc + 2] & _TOK_MASK

    def put_token_back(self) -> None:
        """`:256-262` — and it **un-finishes** the program when the token was EOF."""
        self.pc -= 1
        if self.pc < 0:
            self.pc = -1
        if self.token == mc.EOF:
            self.done = False

    # -- statements, `:264-354` ----------------------------------------------------------

    def do_statements(self) -> None:
        """`:264-267`."""
        while not self.done:
            self.do_statement()

    def do_statement(self) -> None:
        """`:269-354` — the statement dispatch.

        The `NUMBER`/`STRING_CONSTANT`/`(`/function arm (`:327-339`) is the language's
        **expression statement**, and it logs: a bare `1+1` on a line prints `2`. It is
        reachable from this port and `log` sends it to `IJ.log`, which is the same window
        ij1 uses.
        """
        self.get_token()
        token = self.token
        if (self.debug_mode != 0 and self.debugger is not None
                and not self.done and token != _SEMI and token != mc.FUNCTION):  # :271-274
            self.debugger.debug(self, self.debug_mode)
            if self.done:
                return
        if token == _WORD:
            if self.pgm.code[self.pc + 1] == _DOT:                # :295
                self.do_string_function()
            else:
                self.do_assignment()
        elif token == _LBRACE:
            self.put_token_back()
            self.do_block()
            return
        elif token == mc.IF:
            self.do_if()
            return
        elif token == _PREDEFINED_FUNCTION:
            self.func.do_function(self.pgm.table[self.tokenAddress].type)
        elif token == _USER_FUNCTION:
            self.run_user_function()
        elif token == mc.FOR:
            self.do_for()
            return
        elif token == mc.VAR:
            self.do_var()
        elif token == mc.RETURN:
            self.do_return()
        elif token == mc.BREAK:
            if self.inLoop:
                raise MacroException(mc.BREAK)
        elif token == mc.CONTINUE:
            if self.inLoop:
                raise MacroException(mc.CONTINUE)
        elif token == mc.ELSE:
            self.error("Else without if")
            return
        elif token == mc.WHILE:
            self.do_while()
            return
        elif token == mc.DO:
            self.do_do()
            return
        elif token == mc.MACRO:
            self.run_first_macro()
            return
        elif token == mc.FUNCTION:
            self.skip_function()
            return
        elif token == _SEMI:
            return
        elif token in (mc.NUMBER, mc.NUMERIC_FUNCTION, mc.STRING_FUNCTION,
                       mc.STRING_CONSTANT, mc.VARIABLE_FUNCTION, _LPAREN):
            self.put_token_back()
            self.inPrint = True
            s = self.get_string()
            self.inPrint = False
            if s is not None and len(s) > 0 and s != "NaN" and s != "[aborted]":
                self.log(s)
            return
        elif token == mc.ARRAY_FUNCTION:
            self.func.get_array_function(self.pgm.table[self.tokenAddress].type)
        elif token == mc.EOF:
            pass
        else:
            if self.evaluating and token == mc.PI:
                self.put_token_back()
                # `:345` is `log(""+getExpression())` — Java's `Double.toString`, **not**
                # `toString(double)` two methods down and not Python's `str`. This read
                # `str(...)` from #578 until #607 built `eval` and could run it: the two
                # agree on 3.5 and disagree on every NaN, infinity and exponent
                # (`str(1e16)` is `1e+16` where Java writes `1.0E16`).
                self.log(java_math.double_string(self.get_expression()))
            else:
                self.error("Statement cannot begin with '"
                           + self.pgm.decode_token(token, self.tokenAddress) + "'")
        if not self.looseSyntax:                                  # :349-353
            self.get_token()
            if self.token != _SEMI and not self.done:
                self.error("';' expected")

    def do_string_function(self) -> None:
        """`:356-363` — a bare `s.length` or `s.substring(1)` on a line, logged.

        **`(pgm.code[pc+2]&0xff)` and not `&TOK_MASK`**, which is ij1's own inconsistency
        and is transcribed: the two masks differ for any token above 255, and every token
        type in this language is below it, so they agree here and the narrower one is what
        is written.
        """
        string_function = (self.pgm.code[self.pc + 2] & 0xFF) == mc.STRING_FUNCTION
        self.put_token_back()
        s = self.get_string() if string_function else str(self.get_expression())
        if s.endswith(".0"):
            s = s[:-2]
        from pyfiji.ij1.ij import IJ

        IJ.log(s)

    def log(self, s: str) -> None:
        """`:365-370`."""
        if self.evaluating:
            self.evalOutput = s
        else:
            from pyfiji.ij1.ij import IJ

            IJ.log(s)

    def _grow_call_stack(self, grow: int) -> None:
        """`growCallStack`, `:373-386` — the line numbers an error message lists.

        The depth is capped at 8 by `:378-379`'s early return, which also stops the
        *decrement* — so a call nested nine deep leaves `callDepth` high on the way out.
        Transcribed as written.
        """
        if self.callStack is None:
            self.callStack = [0] * 10
            self.callDepth = 0
        if self.callDepth < 0 or self.callDepth > 8:
            return
        if grow == 1:
            self.callStack[self.callDepth] = self.pgm.lineNumbers[self.pc]
            self.callDepth += 1
        if grow == -1 and self.callDepth > 0:
            self.callDepth -= 1

    # -- user functions, `:388-524` ------------------------------------------------------

    def run_user_function(self) -> Variable | None:
        """`:388-413`.

        Arguments are evaluated in the *caller's* scope and pushed, then `setupArgs` walks
        the **declaration's** parameter list and stamps each pushed `Variable`'s
        `symTabIndex` with the parameter's symbol — so a function body sees its arguments
        under the names it declared, and `startOfLocals` is what stops it seeing the
        caller's. `trimStack` puts both back.
        """
        self._grow_call_stack(1)
        new_pc = int(self.tokenValue)
        save_start_of_locals = self.startOfLocals
        self.startOfLocals = self.topOfStack + 1
        save_tos = self.topOfStack
        n_args = self.push_args()
        save_pc = self.pc
        value = None
        self.pc = new_pc
        self.setup_args(n_args)
        save_in_function = self.inFunction
        self.inFunction = True
        try:
            self.do_block()
        except ReturnException as e:
            value = Variable(0, e.value, e.str, e.array)
            if value.get_array() is not None and e.arraySize != 0:
                value.set_array_size(e.arraySize)
        self.inFunction = save_in_function
        self.pc = save_pc
        self.trim_stack(save_tos, save_start_of_locals)
        self._grow_call_stack(-1)
        return value

    def push_args(self) -> int:
        """`:416-504` — **eight ways to read one argument**, chosen by two tokens of
        look-ahead.

        The eight arms exist because an argument's *type* decides how it is evaluated and
        the parser has not evaluated anything yet: a string constant goes to `getString`, a
        bare variable is copied by reference if it holds an array, a simple call to another
        user function is run so its return type survives, and everything else falls to
        `getExpression`. `nextPlus` — `code[pc+2]&0xff` — is the second token, and the
        `WORD` arms are told apart by whether it is `,`/`)`, `[`, `.` or `+`.
        """
        self.get_left_paren()
        count = 0
        args: list[Variable | None] = [None] * MAX_ARGS
        if self.next_token() != _RPAREN:
            while True:
                if count == MAX_ARGS:
                    self.error("Too many arguments")
                nxt = self.next_token()
                next_plus = self.pgm.code[self.pc + 2] & 0xFF
                if nxt in (mc.STRING_CONSTANT, mc.STRING_FUNCTION):
                    args[count] = Variable(0, 0.0, self.get_string())
                elif nxt == mc.USER_FUNCTION:
                    save_pc = self.pc
                    self.get_token()
                    simple = self.is_simple_function_call(False)
                    self.pc = save_pc
                    if simple:
                        self.get_token()
                        v2 = self.run_user_function()
                        if v2 is None:
                            self.error("No return value")
                        args[count] = v2
                    else:
                        args[count] = Variable(0, self.get_expression(), None)
                elif nxt == mc.WORD and next_plus in (_COMMA, _RPAREN):
                    value = 0.0
                    array = None
                    array_size = 0
                    string = None
                    self.get_token()
                    v = self.lookup_variable()
                    if v is not None:
                        vtype = v.get_type()
                        if vtype == variable_module.VALUE:
                            value = v.get_value()
                        elif vtype == variable_module.ARRAY:
                            array = v.get_array()
                            array_size = v.get_array_size()
                        else:
                            string = v.get_string()
                    args[count] = Variable(0, value, string, array)
                    if array is not None:
                        args[count].set_array_size(array_size)
                elif nxt == mc.WORD and next_plus == _LBRACKET:
                    save_pc = self.pc
                    self.get_token()
                    v = self.lookup_variable()
                    v = self.get_array_element(v)
                    if v.get_string() is not None:
                        args[count] = Variable(0, 0.0, v.get_string(), None)
                    else:
                        self.pc = save_pc
                        args[count] = Variable(0, self.get_expression(), None)
                elif nxt == mc.WORD and next_plus == _DOT:
                    string_function = (self.pgm.code[self.pc + 3] & 0xFF) == 136
                    if string_function:
                        args[count] = Variable(0, 0.0, self.func.get_string(), None)
                    else:
                        args[count] = Variable(0, self.get_expression(), None)
                elif next_plus == _PLUS and nxt == mc.WORD:
                    save_pc = self.pc
                    self.get_token()
                    v = self.lookup_variable()
                    is_string = v is not None and v.get_type() == variable_module.STRING
                    self.pc = save_pc
                    if is_string:
                        args[count] = Variable(0, 0.0, self.get_string())
                    else:
                        args[count] = Variable(0, self.get_expression(), None)
                elif nxt == mc.ARRAY_FUNCTION:
                    self.get_token()
                    array = self.func.get_array_function(
                        self.pgm.table[self.tokenAddress].type)
                    args[count] = Variable(0, 0, None, array)
                else:
                    args[count] = Variable(0, self.get_expression(), None)
                count += 1
                self.get_token()
                if self.token != _COMMA:
                    break
            self.put_token_back()
        n_args = count
        # **Pushed in reverse**, which `setupArgs` then walks back down (`:508-516`).
        while count > 0:
            count -= 1
            self.push_variable(args[count])
        self.get_right_paren()
        return n_args

    def setup_args(self, n_args: int) -> None:
        """`:506-524` — rename the pushed arguments to the declaration's parameters."""
        self.get_left_paren()
        i = self.topOfStack
        count = n_args
        if self.next_token() != _RPAREN:
            while True:
                self.get_token()
                if i >= 0:
                    self.stack[i].symTabIndex = self.tokenAddress
                i -= 1
                count -= 1
                self.get_token()
                if self.token != _COMMA:
                    break
            self.put_token_back()
        self._idx_tos = -2
        if count != 0:
            self.error(f"{n_args} argument{'' if n_args == 1 else 's'} expected")
        self.get_right_paren()

    def do_return(self) -> None:
        """`:530-590` — and **a top-level `return` is not the same statement**.

        Inside a function it throws the cached `ReturnException`; at top level it calls
        `finishUp`, refuses anything but a string, and sets `done`. So `return 1` in a
        macro is an error and `return "x"` is the macro's value.
        """
        value = 0.0
        string = None
        array = None
        array_size = 0
        self.get_token()
        if self.token == _LPAREN:
            nxt = self.pgm.code[self.pc + 1]
            if ((nxt & mc.TOK_MASK) == mc.STRING_CONSTANT
                    or (nxt & mc.TOK_MASK) == mc.STRING_FUNCTION
                    or self.is_string(self.pc + 1)):
                self.error("String enclosed in parens")
        if self.token != _SEMI:
            is_string = self.token in (mc.STRING_CONSTANT, mc.STRING_FUNCTION)
            is_array_function = self.token == mc.ARRAY_FUNCTION
            if self.token == mc.WORD:
                v = self.lookup_local_variable(self.tokenAddress)
                if v is not None and self.next_token() == _SEMI:
                    array = v.get_array()
                    if array is not None:
                        array_size = v.get_array_size()
                    is_string = v.get_string() is not None
                elif v is not None and self.next_token() == _PLUS:
                    is_string = v.get_type() == variable_module.STRING
            self.put_token_back()
            if is_string:
                string = self.get_string()
            elif is_array_function:
                self.get_token()
                array = self.func.get_array_function(self.pgm.table[self.tokenAddress].type)
            elif array is None:
                if ((self.pgm.code[self.pc + 2] & 0xFF) == _LBRACKET
                        and self.next_token() == mc.WORD):
                    save_pc = self.pc
                    self.get_token()
                    v = self.lookup_variable()
                    v = self.get_array_element(v)
                    self.pc = save_pc
                    if v.get_string() is not None:
                        string = self.get_string()
                    else:
                        value = self.get_expression()
                else:
                    value = self.get_expression()
        if self.inFunction:
            if self.returnException is None:
                self.returnException = ReturnException()
            self.returnException.value = value
            self.returnException.str = string
            self.returnException.array = array
            self.returnException.arraySize = array_size
            raise self.returnException
        self.finish_up()
        if value != 0.0 or array is not None:
            self.error("Macros can only return strings")
        self.returnValue = string
        self.done = True

    # -- loops and blocks, `:592-823` ----------------------------------------------------

    def do_for(self) -> None:
        """`:592-660` — and the loop body is found **once** and then jumped to.

        `startPC` is zero on the first pass, which sends the parser through `:626-631`
        scanning for the closing `)`; after that `pc = startPC` skips the scan. So the
        condition is re-parsed every iteration and the header is not.

        The `catch` takes `BREAK` only. A `CONTINUE` is swallowed by the empty tail of the
        handler and control reaches `pc = incPC` below, which is why `continue` runs the
        increment — see `macro_exception.py`.
        """
        save_loose_syntax = self.looseSyntax
        self.looseSyntax = False
        self.loopDepth += 1
        self.inLoop = True
        self.get_token()
        if self.token != _LPAREN:
            self.error("'(' expected")
        self.get_token()
        if self.token != mc.VAR:
            self.put_token_back()
        while True:
            if self.next_token() != _SEMI:
                self.get_assignment_expression()
            self.get_token()
            if self.token != _COMMA:
                break
        if self.token != _SEMI:
            self.error("';' expected")
        cond_pc = self.pc
        start_pc = 0
        cond = 1.0
        while True:
            if self.pgm.code[self.pc + 1] != _SEMI:
                cond = self.get_logical_expression()
            if start_pc == 0:
                self.check_boolean(cond)
            self.get_token()
            if self.token != _SEMI:
                self.error("';' expected")
            inc_pc = self.pc
            if start_pc != 0:
                self.pc = start_pc
            else:
                while self.token != _RPAREN:
                    self.get_token()
                    if self.token in (_LBRACE, _SEMI, _LPAREN) or self.done:
                        self.error("')' expected")
            start_pc = self.pc
            if cond == 1:
                try:
                    self.do_statement()
                except MacroException as e:
                    if e.get_type() == mc.BREAK:
                        self.pc = start_pc
                        self.skip_statement()
                        break
            else:
                self.skip_statement()
                break
            self.pc = inc_pc
            while True:
                if self.next_token() != _RPAREN:
                    self.get_assignment_expression()
                self.get_token()
                if self.token != _COMMA:
                    break
            self.pc = cond_pc
        self.looseSyntax = save_loose_syntax
        self.loopDepth -= 1
        if self.loopDepth == 0:
            self.inLoop = False

    def do_while(self) -> None:
        """`:662-688` — **and `looseSyntax` is never restored.**

        `doFor` saves and restores it (`:593`, `:656`); this method and `doDo:691` set it
        false and leave it there, so every statement *after* a `while` in the same program
        is parsed strictly. Transcribed as ij1 has it, because a macro whose last statement
        lacks a `;` runs before a `while` and errors after one.
        """
        self.looseSyntax = False
        self.loopDepth += 1
        self.inLoop = True
        save_pc = self.pc
        while True:
            self.pc = save_pc
            is_true = self.get_boolean()
            if is_true:
                try:
                    self.do_statement()
                except MacroException as e:
                    if e.get_type() == mc.BREAK:
                        self.pc = save_pc
                        self.get_boolean()
                        self.skip_statement()
                        break
            else:
                self.skip_statement()
            if not (is_true and not self.done):
                break
        self.loopDepth -= 1
        if self.loopDepth == 0:
            self.inLoop = False

    def do_do(self) -> None:
        """`:690-703` — and **it sets neither `inLoop` nor `loopDepth`**.

        So `break` inside a `do`/`while` is `doStatement:289`'s `if (inLoop)` reading false
        and the statement doing *nothing* — unless the `do` is nested in a `for` or a
        `while`, in which case the break unwinds to that one. ij1's own asymmetry.
        """
        self.looseSyntax = False
        save_pc = self.pc
        while True:
            self.do_statement()
            self.get_token()
            if self.token != mc.WHILE:
                self.error("'while' expected")
            is_true = self.get_boolean()
            if is_true:
                self.pc = save_pc
            if not (is_true and not self.done):
                break

    def do_block(self) -> None:
        """`:705-718`."""
        self.get_token()
        if self.token != _LBRACE:
            self.error("'{' expected")
        while not self.done:
            self.get_token()
            if self.token == _RBRACE:
                break
            self.put_token_back()
            self.do_statement()
        if self.token != _RBRACE:
            self.error("'}' expected")

    def skip_statement(self) -> None:
        """`:720-761` — the parser's other half, which walks a statement without running it.

        Every branch of `doStatement` needs a twin here, and the pair is what makes an
        untaken `if` arm cost a scan rather than an evaluation.
        """
        if self.done:
            return
        self.get_token()
        token = self.token
        if token in (mc.PREDEFINED_FUNCTION, mc.USER_FUNCTION, mc.VAR, mc.WORD, _LPAREN,
                     mc.PLUS_PLUS, mc.RETURN, mc.ARRAY_FUNCTION, mc.NUMERIC_FUNCTION,
                     mc.STRING_FUNCTION, mc.VARIABLE_FUNCTION):
            self.skip_simple_statement()
        elif token == mc.IF:
            self.skip_parens()
            self.skip_statement()
            self.get_token()
            if self.token == mc.ELSE:
                self.skip_statement()
            else:
                self.put_token_back()
        elif token == mc.FOR:
            self.skip_parens()
            self.skip_statement()
        elif token == mc.WHILE:
            self.skip_parens()
            self.skip_statement()
        elif token == mc.DO:
            self.skip_statement()
            self.get_token()
            self.skip_parens()
        elif token in (mc.BREAK, mc.CONTINUE, _SEMI):
            pass
        elif token == _LBRACE:
            self.put_token_back()
            self.skip_block()
        else:
            self.error("Skipped statement cannot begin with '"
                       + self.pgm.decode_token(token, self.tokenAddress) + "'")

    def skip_block(self) -> None:
        """`:763-776`."""
        count = 0
        while True:
            self.get_token()
            if self.token == _LBRACE:
                count += 1
            elif self.token == _RBRACE:
                count -= 1
            elif self.done:
                self.error("'}' expected")
                return
            if count <= 0:
                break

    def skip_parens(self) -> None:
        """`:778-791`."""
        count = 0
        while True:
            self.get_token()
            if self.token == _LPAREN:
                count += 1
            elif self.token == _RPAREN:
                count -= 1
            elif self.done:
                self.error("')' expected")
                return
            if count <= 0:
                break

    def skip_simple_statement(self) -> None:
        """`:793-804` — read to the `;`.

        The `PREDEFINED_FUNCTION` guard is `pgm.code[pc-1]!='.'`, so `Stack.setPosition` on
        a skipped line is not mistaken for a missing semicolon.
        """
        finished = self.done
        self.get_token()
        while not finished and not self.done:
            if self.token == _SEMI:
                finished = True
            elif (self.token == mc.ELSE
                  or (self.token == mc.PREDEFINED_FUNCTION
                      and self.pgm.code[self.pc - 1] != _DOT)):
                self.error("';' expected")
            else:
                self.get_token()

    def skip_function(self) -> None:
        """`:807-811`."""
        self.get_token()
        self.skip_parens()
        self.skip_block()

    def run_first_macro(self) -> None:
        """`:813-818`."""
        self.get_token()
        self.do_block()
        self.done = True
        self.finish_up()

    def skip_macro(self) -> None:
        """`:820-823`."""
        self.get_token()
        self.skip_block()

    # -- assignment, `:825-1109` ---------------------------------------------------------

    def do_assignment(self) -> None:
        """`:825-842`."""
        nxt = self.pgm.code[self.pc + 1] & 0xFF
        if nxt == _LBRACKET:
            self.do_array_element_assignment()
            return
        vtype = self.get_expression_type()
        if vtype == _VAL_VALUE:
            self.put_token_back()
            value = self.get_assignment_expression()
            if self.evaluating:
                # `:840` is `log(""+value)` — the same `Double.toString` as `:345` and the
                # same correction, for the same reason. **This is the arm every `expr` case
                # of `macro-reference.tsv` takes**, because each one is `v=<expression>`, so
                # the committed `d` field is literally what this statement must produce.
                self.log(java_math.double_string(value))
        elif vtype == _VAL_STRING:
            self.do_string_assignment()
        elif vtype == _VAL_ARRAY:
            self.do_array_assignment()
        elif vtype == _USER_FUNCTION:
            self.do_user_function_assignment()
        elif vtype == _STRING_FUNCTION:
            self.do_numeric_string_assignment()
        else:
            self.put_token_back()
            value = self.get_assignment_expression()
            if self.evaluating:
                self.log(java_math.double_string(value))

    def get_expression_type(self) -> int:
        """`:844-915` — the look-ahead the module docstring describes.

        The `DIALOG`, `FILE` and `LIST` arms name specific *member* functions whose return
        is numeric even though their receiver is a `STRING_FUNCTION`; none of those three
        receivers is built, so those arms are reachable only by a macro that would fail one
        statement later. They are transcribed because the arm is a **parse** decision and
        getting it wrong would change how the statement is read rather than what it
        answers.
        """
        right_side_token = self.pgm.code[self.pc + 2]
        tok = right_side_token & 0xFF
        if tok == _WORD:
            v = self.lookup_variable_at(right_side_token >> _TOK_SHIFT)
            if v is None or (v._array is None and v._str is None):
                return _VAL_VALUE
            if v._array is None:
                if self.is_string(self.pc + 2):
                    return _VAL_STRING
                return _VAL_VALUE
            if self.pgm.code[self.pc + 3] == _DOT:
                return _VAL_VALUE
            if self.pgm.code[self.pc + 3] != _LBRACKET:
                return _VAL_ARRAY
            save_pc = self.pc
            self.get_token()
            self.get_token()
            self.checkingType = True
            index = self.get_index()
            self.checkingType = False
            self.pc = save_pc - 1
            self.get_token()
            array = v.get_array()
            if index < 0 or index >= len(array):
                return _VAL_VALUE
            return array[index].get_type()
        if tok == _NUMBER:
            return _VAL_VALUE
        if tok == _STRING_CONSTANT:
            return _VAL_STRING
        if tok == _STRING_FUNCTION:
            address = right_side_token >> _TOK_SHIFT
            ftype = self.pgm.table[address].type
            if ftype == mc.DIALOG:
                name = self.pgm.table[self.pgm.code[self.pc + 4] >> _TOK_SHIFT].str
                if name in ("getNumber", "getCheckbox"):
                    return _STRING_FUNCTION
            elif ftype == mc.FILE:
                name = self.pgm.table[self.pgm.code[self.pc + 4] >> _TOK_SHIFT].str
                if name in ("exists", "isDirectory", "length", "getLength",
                            "rename", "delete"):
                    return _STRING_FUNCTION
            elif ftype == mc.LIST:
                name = self.pgm.table[self.pgm.code[self.pc + 4] >> _TOK_SHIFT].str
                if name == "getValue":
                    return _STRING_FUNCTION
            elif self.numeric_string_function(self.pc + 2):
                return _VAL_VALUE
            return _VAL_STRING
        if tok == _ARRAY_FUNCTION:
            return _VAL_ARRAY
        if tok == _USER_FUNCTION:
            return _USER_FUNCTION
        if tok == _VARIABLE_FUNCTION:
            if self.is_string(self.pc + 2):
                return _VAL_STRING
            name = self.pgm.table[self.pgm.code[self.pc + 4] >> _TOK_SHIFT].str
            if name in ("getColumn", "toArray"):
                return _VAL_ARRAY
        return _VAL_VALUE

    def do_numeric_string_assignment(self) -> None:
        """`:918-926` — `n = Dialog.getNumber()` and its five siblings."""
        self.put_token_back()
        self.get_token()
        v = self.lookup_local_variable(self.tokenAddress)
        if v is None:
            v = self.push(self.tokenAddress, 0.0, None)
        self.get_token()
        if self.token != _ASSIGN:
            self.error("'=' expected")
        v.set_value(self.get_expression())

    def do_array_element_assignment(self) -> None:
        """`:928-1009` — including `expandableArrays`' grow-by-half rule at `:949-966`."""
        v = self.lookup_local_variable(self.tokenAddress)
        if v is None:
            self.error("Undefined identifier")
        if (self.pgm.code[self.pc + 5] == _SEMI
                and self.pgm.code[self.pc + 4] in (mc.PLUS_PLUS, mc.MINUS_MINUS)):
            self.put_token_back()
            self.get_factor()
            return
        index = self.get_index()
        expression_type = self.get_expression_type()
        if expression_type == variable_module.ARRAY:
            self.error("Arrays of arrays not supported")
        self.get_token()
        op = self.token
        if op not in (_ASSIGN, mc.PLUS_EQUAL, mc.MINUS_EQUAL, mc.MUL_EQUAL, mc.DIV_EQUAL):
            self.error("'=', '+=', '-=', '*=' or '/=' expected")
            return
        if op != _ASSIGN and expression_type in (variable_module.STRING,
                                                 variable_module.ARRAY):
            self.error("'=' expected")
            return
        array = v.get_array()
        if array is None:
            self.error("Array expected")
        if index < 0:
            self.error("Negative index")
        if index >= len(array):
            if not self.func.expandableArrays:
                self.error(f"Index ({index}) out of range")
            # `:952` — the new length is `index + len/2 + 1`, not `index+1`.
            new_length = index + len(array) // 2 + 1
            strings = len(array) > 0 and array[0].get_string() is not None
            array2 = []
            for i in range(new_length):
                if i < len(array):
                    array2.append(array[i])
                else:
                    filler = Variable(0, float("nan"), None)
                    if strings:
                        filler.set_string("undefined")
                    array2.append(filler)
            v.set_array(array2)
            v.set_array_size(index + 1)
            array = v.get_array()
        size = v.get_array_size()
        if index + 1 > size:
            v.set_array_size(index + 1)
        if expression_type == variable_module.STRING:
            array[index].set_string(self.get_string())
        elif expression_type == variable_module.ARRAY:
            self.get_token()
            if self.token == mc.ARRAY_FUNCTION:
                array[index].set_array(
                    self.func.get_array_function(self.pgm.table[self.tokenAddress].type))
        elif expression_type == mc.USER_FUNCTION:
            save_pc = self.pc
            self.get_token()
            simple = self.is_simple_function_call(True)
            self.pc = save_pc
            if simple:
                self.get_token()
                v2 = self.run_user_function()
                if v2 is None:
                    self.error("No return value")
                if self.done:
                    return
                if v2.get_type() == variable_module.VALUE:
                    array[index].set_value(v2.get_value())
                else:
                    array[index].set_string(v2.get_string())
            else:
                array[index].set_value(self.get_expression())
        else:
            if op == _ASSIGN:
                array[index].set_value(self.get_expression())
            elif op == mc.PLUS_EQUAL:
                array[index].set_value(array[index].get_value() + self.get_expression())
            elif op == mc.MINUS_EQUAL:
                array[index].set_value(array[index].get_value() - self.get_expression())
            elif op == mc.MUL_EQUAL:
                array[index].set_value(array[index].get_value() * self.get_expression())
            elif op == mc.DIV_EQUAL:
                array[index].set_value(
                    java_math.divide(array[index].get_value(), self.get_expression()))

    def do_user_function_assignment(self) -> None:
        """`:1011-1044`."""
        self.put_token_back()
        save_pc = self.pc
        self.get_token()
        self.get_token()
        self.get_token()
        simple = self.is_simple_function_call(True)
        self.pc = save_pc
        if not simple:
            self.get_assignment_expression()
            return
        self.get_token()
        v1 = self.lookup_local_variable(self.tokenAddress)
        if v1 is None:
            v1 = self.push(self.tokenAddress, 0.0, None)
        self.get_token()
        if self.token != _ASSIGN:
            self.error("'=' expected")
        self.get_token()
        v2 = self.run_user_function()
        if v2 is None:
            self.error("No return value")
        if self.done:
            return
        vtype = v2.get_type()
        if vtype == variable_module.VALUE:
            v1.set_value(v2.get_value())
        elif vtype == variable_module.ARRAY:
            v1.set_array(v2.get_array())
            v1.set_array_size(v2.get_array_size())
        else:
            v1.set_string(v2.get_string())

    def is_simple_function_call(self, assignment: bool) -> bool:
        """`:1046-1062` — *is the call the whole of what follows?*

        Scan to the matching `)` and look at the next token: a `;` for an assignment, a `,`
        or `)` for an argument. If it is anything else the call is part of a larger
        expression and has to go through `getExpression`, which discards a string or array
        return.
        """
        count = 0
        while True:
            self.get_token()
            if self.token == _LPAREN:
                count += 1
            elif self.token == _RPAREN:
                count -= 1
            elif self.done:
                self.error("')' expected")
            if count <= 0:
                break
        self.get_token()
        if assignment:
            return self.token == _SEMI
        return self.token in (_COMMA, _RPAREN)

    def do_string_assignment(self) -> None:
        """`:1064-1079` — and `+=` is the only compound operator a string takes."""
        v = self.lookup_local_variable(self.tokenAddress)
        if v is None:
            if self.next_token() == _ASSIGN:
                v = self.push(self.tokenAddress, 0.0, None)
            else:
                self.error("Undefined identifier")
        self.get_token()
        if self.token == _ASSIGN:
            v.set_string(self.get_string())
        elif self.token == mc.PLUS_EQUAL:
            v.set_string(v.get_string() + self.get_string())
        else:
            self.error("'=' or '+=' expected")

    def do_array_assignment(self) -> None:
        """`:1081-1109` — **by reference**: `b=a` makes `b` the *same* array as `a`."""
        v = self.lookup_local_variable(self.tokenAddress)
        if v is None:
            if self.next_token() == _ASSIGN:
                v = self.push(self.tokenAddress, 0.0, None)
            else:
                self.error("Undefined identifier")
        self.get_token()
        if self.token != _ASSIGN:
            self.error("'=' expected")
            return
        self.get_token()
        if self.token == mc.ARRAY_FUNCTION:
            v.set_array(self.func.get_array_function(self.pgm.table[self.tokenAddress].type))
        elif self.token == mc.WORD:
            v2 = self.lookup_variable()
            v.set_array(v2.get_array())
            v.set_array_size(v2.get_array_size())
        elif self.token == mc.VARIABLE_FUNCTION:
            v2 = self.func.get_variable_function(self.pgm.table[self.tokenAddress].type)
            array = v2.get_array()
            if array is None:
                self.error("Array expected")
            v.set_array(array)
        else:
            self.error("Array expected")

    # -- conditions, `:1111-1306` --------------------------------------------------------

    def do_if(self) -> None:
        """`:1111-1130` — and the `else` look-ahead tolerates one stray `;`."""
        self.looseSyntax = False
        b = self.get_boolean()
        if b:
            self.do_statement()
        else:
            self.skip_statement()
        nxt = self.next_token()
        if nxt == _SEMI:
            self.get_token()
            nxt = self.next_token()
        if nxt == mc.ELSE:
            self.get_token()
            if b:
                self.skip_statement()
            else:
                self.do_statement()

    def get_boolean(self) -> bool:
        """`:1132-1138`."""
        self.get_left_paren()
        value = self.get_logical_expression()
        self.check_boolean(value)
        self.get_right_paren()
        return value != 0.0

    def get_logical_expression(self) -> float:
        """`:1140-1155` — `&&` and `||`, **right-associative and not short-circuiting**.

        `v2 = getLogicalExpression()` recurses before the operator is applied, so a chain
        groups to the right and *both* sides are evaluated whatever the left one was. Then
        `checkBoolean` refuses anything that is not exactly 0 or 1 — so `2 && 1` is an
        error rather than true, and the combination is an integer `&` or `|`.
        """
        v1 = self.get_boolean_expression()
        nxt = self.pgm.code[self.pc + 1] & _TOK_MASK
        if nxt != _LOGICAL_AND and nxt != _LOGICAL_OR:
            return v1
        self.check_boolean(v1)
        self.get_token()
        op = self.token
        v2 = self.get_logical_expression()
        self.check_boolean(v2)
        if op == _LOGICAL_AND:
            return float(java_math.cast_int(v1) & java_math.cast_int(v2))
        if op == _LOGICAL_OR:
            return float(java_math.cast_int(v1) | java_math.cast_int(v2))
        return v1

    def get_boolean_expression(self) -> float:
        """`:1157-1205` — the six comparisons, and the string fork above them.

        **A lone string is a boolean**: `:1196-1203`, reached when there is no comparison
        operator, maps `"true"` to 1, `"false"` to 0 and everything else through
        `Tools.parseDouble` to NaN. `checkBoolean` then refuses the NaN, which is how
        `if (s)` on an arbitrary string becomes an error rather than a truthiness test.
        """
        v1 = 0.0
        s1 = None
        code = self.pgm.code
        nxt = code[self.pc + 1]
        tok = nxt & _TOK_MASK
        if (tok == _STRING_CONSTANT or tok == _STRING_FUNCTION
                or ((tok == _WORD or (nxt & 0xFF) == _VARIABLE_FUNCTION)
                    and self.is_string(self.pc + 1))):
            if self.numeric_string_function(self.pc + 1):
                v1 = self.get_expression()
            else:
                s1 = self.get_string()
        else:
            v1 = self.get_expression()
        nxt = code[self.pc + 1] & _TOK_MASK
        if _EQ <= nxt <= _LTE:
            self.get_token()
            op = self.token
            if s1 is not None:
                return self.compare_strings(s1, self.get_string(), op)
            v2 = self.get_expression()
            if op == _EQ:
                v1 = 1.0 if v1 == v2 else 0.0
            elif op == _NEQ:
                v1 = 1.0 if v1 != v2 else 0.0
            elif op == _GT:
                v1 = 1.0 if v1 > v2 else 0.0
            elif op == _GTE:
                v1 = 1.0 if v1 >= v2 else 0.0
            elif op == _LT:
                v1 = 1.0 if v1 < v2 else 0.0
            elif op == _LTE:
                v1 = 1.0 if v1 <= v2 else 0.0
        elif s1 is not None:
            if s1 == "true":
                v1 = 1.0
            elif s1 == "false":
                v1 = 0.0
            else:
                v1 = _parse_double(s1)
        return v1

    def numeric_string_function(self, loc: int) -> bool:
        """`:1207-1219` — *does this `STRING_FUNCTION` end in a numeric member?*

        `s.length` and `getTitle().length` are the shapes: a string function followed by a
        `.` whose member is not itself a string function.
        """
        if (self.pgm.code[loc] & mc.TOK_MASK) != mc.STRING_FUNCTION:
            return False
        address = self.pgm.code[loc] >> mc.TOK_SHIFT
        ftype = self.pgm.table[address].type
        if ftype in (mc.VARIABLE_FUNCTION, mc.DIALOG, mc.FILE, mc.STRING, mc.EXT,
                     mc.LIST, mc.IJ_CALL):
            return False
        if (self.pgm.code[loc + 1] == _DOT
                and (self.pgm.code[loc + 2] & 0xFF) != mc.STRING_FUNCTION):
            return True
        if (self.pgm.code[loc + 1] == _LPAREN and self.pgm.code[loc + 2] == _RPAREN
                and self.pgm.code[loc + 3] == _DOT
                and (self.pgm.code[loc + 4] & 0xFF) != mc.STRING_FUNCTION):
            return True
        return False

    def is_string(self, pc_loc: int) -> bool:
        """`:1222-1246`."""
        code = self.pgm.code
        tok = code[pc_loc]
        if (tok & _TOK_MASK) == _WORD:
            v = self.lookup_variable_at(tok >> _TOK_SHIFT)
            if v is None or (v._array is None and v._str is None):
                return False
            if code[pc_loc + 1] == _LBRACKET:
                array = v.get_array()
                if array is not None and len(array) > 0:
                    return array[0].get_type() == _VAL_STRING
            if v._array is not None:
                return False
            if ((code[pc_loc + 1] & 0xFF) == _DOT
                    and (code[pc_loc + 2] & 0xFF) != _STRING_FUNCTION):
                return False
            return True
        if (tok & 0xFF) == _VARIABLE_FUNCTION:
            from pyfiji.ij1.functions import Functions

            address = tok >> _TOK_SHIFT
            ftype = self.pgm.table[address].type
            name = self.pgm.table[code[pc_loc + 2] >> _TOK_SHIFT].str
            if Functions.is_string_function(name, ftype):
                return True
        return False

    @staticmethod
    def compare_strings(s1: str, s2: str, op: int) -> float:
        """`:1248-1273` — **`compareToIgnoreCase`**, so `"abc"=="ABC"` is true.

        Case-blind string comparison is the language's rule and not a convenience: the
        reference's `strcmp_case` row is that, and it is the one thing about the six
        comparisons that a reader of the operator table cannot guess.

        `String.compareToIgnoreCase` upper-cases then lower-cases each character before
        comparing (`String.CASE_INSENSITIVE_ORDER`), which is `str.casefold()`'s nearest
        Python equivalent but not the same for a handful of characters. The sign of the
        result is all that is read, so `_compare_ignore_case` spells Java's own loop.
        """
        result = _compare_ignore_case(s1, s2)
        if op == mc.EQ:
            return 1.0 if result == 0 else 0.0
        if op == mc.NEQ:
            return 1.0 if result != 0 else 0.0
        if op == mc.GT:
            return 1.0 if result > 0 else 0.0
        if op == mc.GTE:
            return 1.0 if result >= 0 else 0.0
        if op == mc.LT:
            return 1.0 if result < 0 else 0.0
        if op == mc.LTE:
            return 1.0 if result <= 0 else 0.0
        return 0.0

    def get_assignment_expression(self) -> float:
        """`:1275-1301`."""
        code = self.pgm.code
        tok_plus2 = code[self.pc + 2]
        if ((code[self.pc + 1] & 0xFF) == _WORD
                and tok_plus2 in _ASSIGN_OPS):
            self.get_token()
            save_address = self.tokenAddress
            v = self.lookup_local_variable(save_address)
            self.get_token()
            op = self.token
            if op == _ASSIGN:
                value = self.get_assignment_expression()
            else:
                value = (v._value if v._str is None else v.get_value()) if v is not None else 0.0
                if op == mc.PLUS_EQUAL:
                    value += self.get_assignment_expression()
                elif op == mc.MINUS_EQUAL:
                    value -= self.get_assignment_expression()
                elif op == mc.MUL_EQUAL:
                    value *= self.get_assignment_expression()
                elif op == mc.DIV_EQUAL:
                    value = java_math.divide(value, self.get_assignment_expression())
            if v is None:
                v = self.push(save_address, 0.0, None)
            v._value = value
            v._str = None
            v._array = None
            return value
        return self.get_logical_expression()

    def check_boolean(self, value: float) -> None:
        """`:1303-1306` — **exactly 0 or 1**, and the message carries the value.

        The message is `"Boolean expression expected: "+value`, a Java `double`
        concatenation, so it is `java_math.double_string` and not Python's `str`.
        """
        if not (value == 0.0 or value == 1.0):
            self.error("Boolean expression expected: " + java_math.double_string(value))

    def do_var(self) -> None:
        """`:1308-1326`."""
        self.get_token()
        while self.token == mc.WORD:
            if self.next_token() == _ASSIGN:
                self.do_assignment()
            else:
                v = self.lookup_variable_at(self.tokenAddress)
                if v is None:
                    self.push(self.tokenAddress, 0.0, None)
            self.get_token()
            if self.token == _COMMA:
                self.get_token()
            else:
                self.put_token_back()
                break

    # -- punctuation, `:1328-1355` -------------------------------------------------------

    def get_left_paren(self) -> None:
        """`:1328-1332`."""
        self.get_token()
        if self.token != _LPAREN:
            self.error("'(' expected")

    def get_right_paren(self) -> None:
        """`:1334-1338`."""
        self.get_token()
        if self.token != _RPAREN:
            self.error("')' expected")

    def get_parens(self) -> None:
        """`:1340-1345` — an **optional** empty argument list, which is why `s.length` and
        `s.length()` are both legal."""
        if self.next_token() == _LPAREN:
            self.get_left_paren()
            self.get_right_paren()

    def get_comma(self) -> None:
        """`:1347-1355` — and under `looseSyntax` a missing comma is pushed back, not an
        error."""
        self.get_token()
        if self.token != _COMMA:
            if self.looseSyntax:
                self.put_token_back()
            else:
                self.error("',' expected")

    # -- errors, `:1357-1494` ------------------------------------------------------------

    def error(self, message: str) -> None:
        """`:1357-1408`, with the dialog and the Debug window named absent above.

        The control flow is transcribed whole, including the two arms that do **not**
        raise: `ignoreErrors` returns at once, and a second error after `done` is already
        set only counts. `errorCount>10` is the backstop that turns a storm into an abort.
        """
        from pyfiji.ij1.window_manager import WindowManager

        self.errorMessage = message
        if self.ignoreErrors:
            return
        self.errorCount += 1
        show_message = not self.done
        self.token = mc.EOF
        self.tokenString = ""
        from pyfiji.ij1.ij import IJ

        IJ.show_status("")
        # `IJ.showProgress(0, 0)` is the **two-argument** overload, which this port spells
        # `show_progress_index`; the one-argument `showProgress(double)` is `show_progress`.
        IJ.show_progress_index(0, 0)
        from pyfiji.ij1 import macro as macro_module

        macro_module.batch_mode = False                           # :1368
        Interpreter.imageTable = None                             # :1369
        Interpreter.imageActivations = None
        WindowManager.set_temp_current_image(None)
        self.wasErrorFlag = True
        if not self.evaluating:
            Interpreter.instance = None
        if show_message and message is not None:
            line = self.get_error_line()
            self.done = True
            if len(line) > 120:
                line = line[:119] + "..."
            call_stack = tuple(self.callStack[jj]
                               for jj in range(self.callDepth - 1, -1, -1)) \
                if (self.callDepth > 0 and self.callStack is not None) else ()
            raise MacroError(message, self.lineNumber, line, call_stack)
        self.done = True
        if self.errorCount > 10:
            raise MacroError(message or "", self.lineNumber, "")

    def get_error_line(self) -> str:
        """`:1477-1494` — the offending line, re-decoded with the bad token in `<>`."""
        save_pc = self.pc
        self.lineNumber = self.pgm.lineNumbers[self.pc]
        while self.pc >= 0 and self.lineNumber == self.pgm.lineNumbers[self.pc]:
            self.pc -= 1
        if self.lineNumber <= 1:
            self.pc = -1
        line = ""
        self.get_token()
        while not self.done and self.lineNumber == self.pgm.lineNumbers[self.pc]:
            s = self.pgm.decode_token(self.token, self.tokenAddress)
            if self.pc == save_pc:
                s = "<" + s + ">"
            line += s + " "
            self.get_token()
        return line

    # -- strings, `:1496-1580` -----------------------------------------------------------

    def get_string(self) -> str:
        """`:1496-1508` — concatenation, left to right, with `+` as the only operator."""
        s = self.get_string_term()
        while True:
            self.get_token()
            if self.token == _PLUS:
                s += self.get_string_term()
            else:
                self.put_token_back()
                break
        return s

    def get_string_term(self) -> str:
        """`:1510-1560`. The `WORD` arm **falls through** when the variable is not a string,
        which is how `"n="+5` reaches `getStringExpression` for the numeric half."""
        from pyfiji.ij1.ij import d2s

        self.get_token()
        token = self.token
        if token == mc.STRING_CONSTANT:
            return self.tokenString
        if token == mc.STRING_FUNCTION:
            return self.func.get_string_function(self.pgm.table[self.tokenAddress].type)
        if token == mc.VARIABLE_FUNCTION:
            if not self.is_string(self.pc):
                self.put_token_back()
                return self.to_string(self.get_string_expression())
            v = self.func.get_variable_function(self.pgm.table[self.tokenAddress].type)
            s = v.get_string()
            if s is None:
                value = v.get_value()
                s = d2s(value, 0) if java_math.cast_int(value) == value \
                    else java_math.double_string(value)
            return s
        if token == mc.USER_FUNCTION:
            v = self.run_user_function()
            if v is None:
                self.error("No return value")
            s = v.get_string()
            if s is None:
                value = v.get_value()
                s = d2s(value, 0) if java_math.cast_int(value) == value \
                    else java_math.double_string(value)
            return s
        if token == mc.WORD:
            s = self.lookup_string_variable()
            if s is not None:
                return s
        self.put_token_back()
        return self.to_string(self.get_string_expression())

    def to_string(self, x: float) -> str:
        """`:1562-1575` — **four decimals, trailing zeros stripped**, and that is the rule
        every `"v=" + v` in the language follows.

        An integral value goes through `IJ.d2s(x,0)`; everything else through
        `IJ.d2s(x,4,9)` — four decimal places unless nine significant digits needs
        scientific notation — and then the trailing zeros and any bare point come off. So
        `1/3` is `"0.3333"` and `1e10` is `"1.0000E10"`, which are the reference's
        `cat_third` and `cat_big` rows.

        `if (evaluating) return ""+x` is the other arm and it is the whole formatting
        difference between a macro and the Macro Interpreter window.
        """
        from pyfiji.ij1.ij import d2s

        if java_math.cast_int(x) == x:
            return d2s(x, 0)
        if self.evaluating:
            return java_math.double_string(x)
        s = d2s(x, 4, 9)
        while s.endswith("0") and "." in s and "E" not in s:
            s = s[:-1]
        if s.endswith("."):
            s = s[:-1]
        return s

    def is_string_function(self) -> bool:
        """`:1577-1580` — `D2S` and nothing else. One caller, in `Functions`."""
        return self.pgm.table[self.tokenAddress].type == mc.D2S

    # -- expressions, `:1582-1819` -------------------------------------------------------

    def get_expression(self) -> float:
        """`:1582-1597` — `+` and `-`, left to right."""
        value = self.get_term()
        code = self.pgm.code
        while True:
            nxt = code[self.pc + 1] & _TOK_MASK
            if nxt == _PLUS:
                self.get_token()
                value += self.get_term()
            elif nxt == _MINUS:
                self.get_token()
                value -= self.get_term()
            else:
                return value

    def get_term(self) -> float:
        """`:1599-1618` — `*`, `/`, `%` **and the five bitwise operators**.

        The module docstring's first finding. `/` and `%` go through `java_math` because
        Java's answers for a zero divisor are infinities and NaN where Python raises, and
        the five bitwise ones because each is a pair of `(int)` casts over a 32-bit result.
        """
        value = self.get_factor()
        code = self.pgm.code
        while True:
            nxt = code[self.pc + 1] & _TOK_MASK
            if nxt not in _TERM_OPS:
                return value
            self.get_token()
            if nxt == _STAR:
                value *= self.get_factor()
            elif nxt == _SLASH:
                value = java_math.divide(value, self.get_factor())
            elif nxt == _PERCENT:
                value = java_math.remainder(value, self.get_factor())
            elif nxt == _AMP:
                value = java_math.band(value, self.get_factor())
            elif nxt == _PIPE:
                value = java_math.bor(value, self.get_factor())
            elif nxt == _CARET:
                value = java_math.bxor(value, self.get_factor())
            elif nxt == _SHIFT_RIGHT:
                value = java_math.shift_right(value, self.get_factor())
            elif nxt == _SHIFT_LEFT:
                value = java_math.shift_left(value, self.get_factor())

    def get_factor(self) -> float:
        """`:1620-1738` — literals, variables, calls, parentheses and the four prefixes.

        The `WORD` arm is the long one and it carries the increments. `prefixValue` is a
        field rather than a parameter because `++v` recurses into `getFactor` and the
        *inner* call is what applies it (`:1694-1697`), and `checkingType` suppresses it
        when `getExpressionType` is only looking.
        """
        self.get_token()
        token = self.token
        if token == _WORD:
            v = self.lookup_variable()
            if v is None:
                return 0.0
            nxt = self.pgm.code[self.pc + 1] & _TOK_MASK
            if nxt != _LBRACKET and nxt != _DOT:
                if v._array is not None:
                    self.get_token()
                    self.error("'[' or '.' expected")
                value = v._value if v._str is None else v.get_value()
                if self.prefixValue != 0 and not self.checkingType:
                    value += self.prefixValue
                    v._value = value
                    v._str = None
                    v._array = None
                    self.prefixValue = 0
                if nxt == _PLUS_PLUS or nxt == _MINUS_MINUS:
                    self.get_token()
                    if not self.checkingType:
                        v._value = value + (1 if self.token == _PLUS_PLUS else -1)
                        v._str = None
                        v._array = None
                return value
            if nxt == _LBRACKET:
                v = self.get_array_element(v)
                value = v.get_value()
                nxt = self.pgm.code[self.pc + 1] & _TOK_MASK
                if nxt == _DOT:
                    value = self.run_numeric_function(v)
                    nxt = self.pgm.code[self.pc + 1] & _TOK_MASK
            else:
                value = self.run_numeric_function(v)
                nxt = self.pgm.code[self.pc + 1] & _TOK_MASK
            if nxt == _PLUS_PLUS or nxt == _MINUS_MINUS:
                self.get_token()
                step = 0 if self.checkingType else 1
                if self.token == _PLUS_PLUS:
                    v.set_value(v.get_value() + step)
                else:
                    v.set_value(v.get_value() - step)
            return value
        if token == _NUMBER:
            return self.tokenValue
        value = 0.0
        if token == _LPAREN:
            value = self.get_logical_expression()
            self.get_right_paren()
        elif token == _MINUS:
            value = -self.get_factor()
        elif token == _NUMERIC_FUNCTION:
            value = self.func.get_function_value(self.pgm.table[self.tokenAddress].type)
        elif token == _STRING_CONSTANT:
            value = _parse_double(self.tokenString)
        elif token == _STRING_FUNCTION:
            s = self.func.get_string_function(self.pgm.table[self.tokenAddress].type)
            if self.next_token() == _DOT:
                self.get_token()
                self.get_token()
                value = self.get_numeric_string_function(s)
            else:
                value = _parse_double(s)
            if s == "NaN":
                value = float("nan")
            elif math.isnan(value):
                self.error("Numeric value expected")
        elif token == _VARIABLE_FUNCTION:
            v = self.func.get_variable_function(self.pgm.table[self.tokenAddress].type)
            if v is None:
                self.error("No return value")
            if v.get_string() is not None:
                self.error("Numeric return value expected")
            else:
                value = v.get_value()
        elif token == _USER_FUNCTION:
            v = self.run_user_function()
            if v is None:
                self.error("No return value")
            if self.done:
                value = 0.0
            elif v.get_string() is not None:
                self.error("Numeric return value expected")
            else:
                value = v.get_value()
        elif token == mc.TRUE:
            value = 1.0
        elif token == mc.FALSE:
            value = 0.0
        elif token == mc.PI:
            value = math.pi
        elif token == mc.NaN:
            value = float("nan")
        elif token == _PLUS_PLUS:
            self.prefixValue = 1
            value = self.get_factor()
        elif token == _MINUS_MINUS:
            self.prefixValue = -1
            value = self.get_factor()
        elif token == _BANG:
            value = self.get_factor()
            if value == 0.0 or value == 1.0:
                value = 1.0 if value == 0.0 else 0.0
            else:
                self.error("Boolean expected")
        elif token == _TILDE:
            value = java_math.bnot(self.get_factor())
        else:
            self.error("Number or numeric function expected")
        return value

    def get_numeric_string_function(self, s: str) -> float:
        """`:1741-1763` — `.length`, `.contains(x)`, `.charAt(n)` and five built-ins."""
        value = float("nan")
        if self.token == mc.WORD:
            if self.tokenString == "length":
                self.get_parens()
                value = float(len(s))
            elif self.tokenString == "contains":
                value = 1.0 if self.func.get_string_arg() in s else 0.0
            elif self.tokenString == "charAt":
                value = float(ord(s[java_math.cast_int(self.func.get_arg())]))
        elif self.token == mc.NUMERIC_FUNCTION:
            ftype = self.pgm.table[self.tokenAddress].type
            if ftype == mc.INDEX_OF:
                value = self.func.index_of(s)
            elif ftype == mc.LAST_INDEX_OF:
                value = self.func.last_index_of(s)
            elif ftype == mc.STARTS_WITH:
                value = 1.0 if s.startswith(self.func.get_string_arg()) else 0.0
            elif ftype == mc.ENDS_WITH:
                value = 1.0 if s.endswith(self.func.get_string_arg()) else 0.0
            elif ftype == mc.MATCHES:
                value = self.func.matches(s)
        else:
            self.error("Numeric function expected")
        return value

    def get_array_element(self, v: Variable) -> Variable:
        """`:1765-1777`."""
        index = self.get_index()
        array = v.get_array()
        if array is None:
            self.error("Array expected")
        if index < 0 or index >= len(array):
            if len(array) == 0:
                self.error("Empty array")
            else:
                self.error(f"Index ({index}) out of 0-{len(array) - 1} range")
        return array[index]

    def run_numeric_function(self, v: Variable) -> float:
        """`:1779-1788` — `a.length` on an array is the **logical** size, not the backing
        one."""
        self.get_token()
        self.get_token()
        if self.token == mc.WORD and v.get_array() is not None \
                and self.tokenString == "length":
            return float(v.get_array_size())
        s = v.get_string()
        if s is None:
            self.error("Array or string expected")
        return self.get_numeric_string_function(s)

    def get_string_expression(self) -> float:
        """`:1790-1819` — `getExpression` with a **two-token pushback**.

        It stops as soon as a `+` is followed by something stringish, putting *both* tokens
        back so the caller's `getString` loop sees the `+`. That is how `"n=" + 1 + "x"`
        splits into a numeric middle and two string ends.
        """
        value = self.get_term()
        while True:
            self.get_token()
            if self.token == _PLUS:
                self.get_token()
                if self.token in (mc.STRING_CONSTANT, mc.STRING_FUNCTION):
                    self.put_token_back()
                    self.put_token_back()
                    break
                if self.token == mc.WORD:
                    v = self.lookup_variable_at(self.tokenAddress)
                    if v is not None and v.get_string() is not None:
                        self.put_token_back()
                        self.put_token_back()
                        break
                self.put_token_back()
                value += self.get_term()
            elif self.token == _MINUS:
                value -= self.get_term()
            else:
                self.put_token_back()
                break
        return value

    # -- the variable stack, `:1821-1917` ------------------------------------------------

    def lookup_local_variable(self, sym_tab_address: int) -> Variable | None:
        """`:1823-1841` — locals from the top down, then globals from the bottom up."""
        if (self._idx_tos != self.topOfStack
                or self._idx_sol != self.startOfLocals
                or self._idx_tog != self.topOfGlobals):
            _sync_var_maps(self)
        return self._local_map.get(sym_tab_address)

    def lookup_variable_at(self, sym_tab_address: int) -> Variable | None:
        """`lookupVariable(int)`, `:1844-1853` — the **whole** stack, top down.

        Named apart from `lookup_variable()` because Java tells the two overloads apart by
        arity and they do different things: this one ignores scope.
        """
        if self.stack is None:
            return None
        if (self._idx_tos != self.topOfStack
                or self._idx_sol != self.startOfLocals
                or self._idx_tog != self.topOfGlobals):
            _sync_var_maps(self)
        return self._var_map.get(sym_tab_address)

    def push_variable(self, var: Variable) -> Variable:
        """`push(Variable,Interpreter)`, `:1855-1864`."""
        if self.stack is None:
            self.stack = [None] * STACK_SIZE
        prev_tos = self.topOfStack
        if prev_tos >= STACK_SIZE - 2:
            self.error("Stack overflow")
        else:
            self.topOfStack = prev_tos + 1
        self.stack[self.topOfStack] = var
        if (self._idx_tos == prev_tos
                and self._idx_sol == self.startOfLocals
                and self._idx_tog == self.topOfGlobals):
            addr = var.symTabIndex
            self._var_map[addr] = var
            if self.topOfStack >= self.startOfLocals or self.topOfStack <= self.topOfGlobals:
                self._local_map[addr] = var
            self._idx_tos = self.topOfStack
        else:
            self._idx_tos = -2
        return var

    def push_globals(self) -> None:
        """`:1866-1876`."""
        if self.pgm.globals is None:
            return
        if self.stack is None:
            self.stack = [None] * STACK_SIZE
        for g in self.pgm.globals:
            self.topOfStack += 1
            self.stack[self.topOfStack] = g
        self.topOfGlobals = self.topOfStack
        self._idx_tos = -2

    def push(self, sym_tab_loc: int, value: float, string: str | None) -> Variable:
        """`push(int,double,String,Interpreter)`, `:1879-1889`."""
        var = Variable(sym_tab_loc, value, string)
        if self.stack is None:
            self.stack = [None] * STACK_SIZE
        prev_tos = self.topOfStack
        if prev_tos >= STACK_SIZE - 2:
            self.error("Stack overflow")
        else:
            self.topOfStack = prev_tos + 1
        self.stack[self.topOfStack] = var
        if (self._idx_tos == prev_tos
                and self._idx_sol == self.startOfLocals
                and self._idx_tog == self.topOfGlobals):
            self._var_map[sym_tab_loc] = var
            if self.topOfStack >= self.startOfLocals or self.topOfStack <= self.topOfGlobals:
                self._local_map[sym_tab_loc] = var
            self._idx_tos = self.topOfStack
        else:
            self._idx_tos = -2
        return var

    def trim_stack(self, previous_tos: int, previous_start_of_locals: int) -> None:
        """`:1891-1896`."""
        for i in range(previous_tos + 1, self.topOfStack + 1):
            self.stack[i] = None
        self.topOfStack = previous_tos
        self.startOfLocals = previous_start_of_locals
        self._idx_tos = -2

    def lookup_variable(self) -> Variable | None:
        """`lookupVariable()`, `:1900-1917` — the current token's variable, or `undefined`."""
        if self.stack is None:
            self.undefined()
            return None
        if (self._idx_tos != self.topOfStack
                or self._idx_sol != self.startOfLocals
                or self._idx_tog != self.topOfGlobals):
            _sync_var_maps(self)
        v = self._var_map.get(self.tokenAddress)
        if v is None:
            self.undefined()
            return self.stack[0] if self.topOfStack >= 0 else None
        return v

    def lookup_string_variable(self) -> str | None:
        """`:1919-1966` — a string variable, an array element, or a `.member` on one."""
        if self.stack is None:
            self.undefined()
            return ""
        found = False
        s = None
        for i in range(self.topOfStack, -1, -1):
            if self.stack[i].symTabIndex == self.tokenAddress:
                v = self.stack[i]
                found = True
                nxt = self.next_token()
                if nxt == _LBRACKET:
                    save_pc = self.pc
                    index = self.get_index()
                    array = v.get_array()
                    if array is None:
                        self.error("Array expected")
                    if index < 0 or index >= len(array):
                        self.error(f"Index ({index}) out of 0-{len(array) - 1} range")
                    s = array[index].get_string()
                    next2 = self.next_token()
                    if s is not None:
                        if next2 == _DOT:
                            s = self.run_string_function(s)
                    else:
                        if next2 in (_RPAREN, _SEMI):
                            s = self.to_string(array[index].get_value())
                        else:
                            self.pc = save_pc - 1
                            self.get_token()
                elif nxt == _DOT:
                    if v.get_string() is not None:
                        s = self.run_string_function(v.get_string())
                else:
                    if v.get_array() is not None:
                        self.get_token()
                        self.error("'[' or '.' expected")
                    s = v.get_string()
                break
        if not found:
            self.undefined()
        return s

    def run_string_function(self, s: str) -> str:
        """`:1968-2013` — the `.member` forms that answer a string."""
        self.get_token()
        self.get_token()
        if self.token == mc.WORD:
            if self.tokenString == "length":
                self.get_parens()
                s = str(len(s))
            elif self.tokenString == "contains":
                s = "true" if self.func.get_string_arg() in s else "false"
            elif self.tokenString == "replaceAll":
                s = self.func.replace(s)
            else:
                s = None
        elif self.token == mc.NUMERIC_FUNCTION:
            ftype = self.pgm.table[self.tokenAddress].type
            if ftype == mc.INDEX_OF:
                s = str(java_math.cast_int(self.func.index_of(s)))
            elif ftype == mc.LAST_INDEX_OF:
                s = str(java_math.cast_int(self.func.last_index_of(s)))
            elif ftype == mc.STARTS_WITH:
                s = "true" if s.startswith(self.func.get_string_arg()) else "false"
            elif ftype == mc.ENDS_WITH:
                s = "true" if s.endswith(self.func.get_string_arg()) else "false"
            elif ftype == mc.MATCHES:
                s = "true" if self.func.matches(s) == 1.0 else "false"
            else:
                s = None
        elif self.token == mc.STRING_FUNCTION:
            ftype = self.pgm.table[self.tokenAddress].type
            if ftype == mc.SUBSTRING:
                s = self.func.substring(s)
            elif ftype == mc.TO_LOWER_CASE:
                self.get_parens()
                s = _to_lower_us(s)
            elif ftype == mc.TO_UPPER_CASE:
                self.get_parens()
                s = _to_upper_us(s)
            elif ftype == mc.REPLACE:
                s = self.func.replace(s)
            elif ftype == mc.TRIM:
                self.get_parens()
                s = _java_trim(s)
            elif ftype == mc.CHARAT:
                index = java_math.cast_int(self.func.get_arg())
                self.func.check_index(index, 0, len(s) - 1)
                s = s[index]
            else:
                s = None
        else:
            s = None
        if s is None:
            self.error("String function expected")
        return s

    def get_index(self) -> int:
        """`:2015-2024`."""
        self.get_token()
        if self.token != _LBRACKET:
            self.error("'['expected")
        index = java_math.cast_int(self.get_expression())
        self.get_token()
        if self.token != _RBRACKET:
            self.error("']' expected")
        return index

    def undefined(self) -> None:
        """`:2026-2041` — **a one-token program is run as a menu command.**

        `getSize()==1` is a two-token program (one word and the EOF), and ij1 looks the
        word up in `Menus.getCommands()` with underscores turned into spaces and runs it.
        That is how `Close_All` works as a macro. The command lookup is this port's
        `menus.get_commands()` and `executer.run` is the runner, so the arm is built.

        **THIS ARM HAD NEVER RUN AND NOTHING IN THE TREE COULD TELL.**
        [#596](https://github.com/aseeber/PyFiji/issues/596) found it calling
        `executer.is_registered` and `IJ.run`, neither of which exists in this port — the
        first was never written and the second is `executer.run`, whose own first line says
        so. So every one-word macro naming a menu command raised `AttributeError` *out of
        the language* rather than running the command or reporting an undefined variable.
        No instrument here could see it: the statement that ends this arm is a `return` and
        not a `raise`, so `claim_audit`'s whole-body walk never looks at it, and the one
        test that reached `undefined` at all
        (`test_an_error_raises_where_ij1_shows_a_dialog_and_then_throws`) runs a two-token
        program and takes the fall-through below. **What finds a dead arm is a row that
        needs it** — `macros/MeasureStack.txt` has none, and the fix is here because the
        ticket that read this function for `run`'s sake read the lines around it too.
        """
        if self.next_token() == _LPAREN:
            self.error("Undefined identifier")
            return
        if self.pgm.get_size() == 1:                              # :2030
            from pyfiji.ij1 import executer, menus

            cmd = self.pgm.decode_token(self.pgm.code[0]).replace("_", " ")   # :2031-2032
            commands = menus.get_commands()                       # :2033
            if commands is not None and commands.get(cmd) is not None:   # :2034
                executer.run(cmd)                                 # :2035
                return
        self.error("Undefined variable")                          # :2037, :2039

    # -- teardown and the API `ImageMath` uses, `:2064-2409` -----------------------------

    def finish_up(self) -> None:
        """`:2064-2099`, of which three statements are built.

        `batchMacro`'s image capture, `func.updateDisplay`, the plot, the key-up trio, the
        RGB weights, the writer, the roi manager and the two tables are each a built-in's
        cleanup and are named absent in the module docstring. What is here is the pair that
        decides *state* — the static `instance` is cleared and, for a top-level macro,
        batch mode and the temp current image with it — and, since
        [#604](https://github.com/aseeber/PyFiji/issues/604), `:2080-2081`.

        **`:2080-2081` arrived with the built-in that sets its flag, which is the shape a
        teardown statement has to arrive in.** It was in the list above while nothing could
        set `showingProgress`; a macro that calls `showProgress` leaves the bar part-full,
        and `IJ.showProgress(0, 0)` is the two-argument overload whose `finalIndex==0`
        reports -1 and *erases* it (`ij1/ij.show_progress_index`). So the statement is not
        "reset a counter": it is the only thing that takes a progress bar off the screen
        after a macro, and building `showProgress` without it would have left one there.
        """
        from pyfiji.ij1 import macro as macro_module
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        if self.batch_macro:                                      # :2065
            self.batch_macro_image = (                            # :2066
                WindowManager.current_image
                or Interpreter.get_last_batch_mode_image())
        if self.func is not None:                                 # :2067
            self.func.update_display()
        Interpreter.instance = None                               # :2068
        if not self.calledMacro or self.batch_macro:              # :2069
            if macro_module.batch_mode:                           # :2070
                self.showingProgress = True                       # :2071
            macro_module.batch_mode = False                       # :2072
            Interpreter.imageTable = None                         # :2073
            Interpreter.imageActivations = None
            WindowManager.set_temp_current_image(None)            # :2074
        if self.showingProgress:                                  # :2080-2081
            IJ.show_progress_index(0, 0)

    def abort_macro(self) -> None:
        """`abortMacro()`, Interpreter.java:2124-2141."""
        from pyfiji.ij1 import macro as macro_module
        from pyfiji.ij1.ij import IJ

        if not self.calledMacro or self.batch_macro:              # :2125
            macro_module.batch_mode = False                       # :2126
            Interpreter.imageTable = None                         # :2127
            Interpreter.imageActivations = None
        self.done = True
        IJ.show_status("Macro aborted")                           # :2131
        if Interpreter.instance is self:
            Interpreter.instance = None                           # :2139

    def set_variable(self, name: str, value) -> None:
        """`:2359-2379` — **the two overloads, and the scan is bottom-up.**

        `for (i=0; i<=topOfStack; i++)` with a `break` on the first hit, so this writes the
        **outermost** variable of that name where `getVariable2` reads the innermost. A
        `str` second argument is `:2370`'s overload and a number is `:2359`'s;
        `ImageMath.applyMacro` only ever calls the numeric one.
        """
        for i in range(self.topOfStack + 1):
            index = self.stack[i].symTabIndex
            if self.pgm.table[index].str == name:
                if isinstance(value, str):
                    self.stack[i].set_string(value)
                else:
                    self.stack[i].set_value(value)
                break

    def get_variable(self, name: str) -> float:
        """`:2381-2389` — bottom-up, NaN when absent. `applyMacro` reads `v` with this."""
        for i in range(self.topOfStack + 1):
            index = self.stack[i].symTabIndex
            if self.pgm.table[index].str == name:
                return self.stack[i].get_value()
        return float("nan")

    def get_variable2(self, name: str) -> float:
        """`:2391-2399` — **top-down**, which is `get_variable`'s opposite and finds the
        innermost."""
        for i in range(self.topOfStack, -1, -1):
            index = self.stack[i].symTabIndex
            if self.pgm.table[index].str == name:
                return self.stack[i].get_value()
        return float("nan")

    def get_string_variable(self, name: str) -> str | None:
        """`:2401-2409` — top-down, like `get_variable2`."""
        for i in range(self.topOfStack, -1, -1):
            index = self.stack[i].symTabIndex
            if self.pgm.table[index].str == name:
                return self.stack[i].get_string()
        return None

    def was_error(self) -> bool:
        """`:2355-2357`."""
        return self.wasErrorFlag

    def is_done(self) -> bool:
        """`done()`, `:2350-2352`."""
        return self.done

    def set_debugger(self, debugger) -> None:
        """`setDebugger(Debugger)`, `Interpreter.java:2292-2298`."""
        self.debugger = debugger                                  # :2293
        if debugger is not None:                                  # :2294
            if self.debug_mode == 0:
                self.debug_mode = 1                               # :2295, Debugger.STEP
        else:
            self.debug_mode = 0                                   # :2297, Debugger.NOT_DEBUGGING

    def get_debugger(self):
        """`getDebugger()`, `Interpreter.java:2301-2303`."""
        return self.debugger                                      # :2302

    def set_debug_mode(self, mode: int) -> None:
        """`setDebugMode(int)`, `Interpreter.java:2305-2307`."""
        self.debug_mode = int(mode)                               # :2306

    def get_debug_mode(self) -> int:
        """Return active debug mode (`0` = `NOT_DEBUGGING`)."""
        return self.debug_mode

    def get_line_number(self) -> int:
        """`getLineNumber()`, `Interpreter.java:2309-2311`."""
        if self.pgm is not None and 0 <= self.pc < len(self.pgm.lineNumbers):
            return self.pgm.lineNumbers[self.pc]                  # :2310
        return self.lineNumber

    def get_variable_names(self) -> list[str]:
        """`getVariableNames()`, `Interpreter.java:2342-2347`."""
        if self.stack is None or self.pgm is None or self.topOfStack < 0:
            return []
        return [
            self.pgm.table[self.stack[i].symTabIndex].str
            for i in range(self.topOfStack + 1)
            if self.stack[i] is not None
        ]

    def get_variables(self) -> list[str]:
        """`getVariables()`, `Interpreter.java:2314-2339` — annotated `name\\tvalue` strings."""
        if self.stack is None or self.pgm is None or self.topOfStack < 0:
            return []
        out: list[str] = []
        for i in range(self.topOfStack + 1):
            var = self.stack[i]
            if var is None:
                continue
            name = self.pgm.table[var.symTabIndex].str
            if i <= self.topOfGlobals:
                name += " (g)"
            out.append(f"{name}\t{var}")
        return out

    @staticmethod
    def get_instance():
        """`getInstance()` — the static every ij1 class reads to ask *is a macro running*."""
        return Interpreter.instance

    @staticmethod
    def is_batch_mode() -> bool:
        """`isBatchMode()`, `:2188-2190` — `batchMode && !tempShowMode`.

        Delegates to `macro.is_batch_mode`, which is ij1's one static read from the module
        fifteen non-macro callers can import. See `macro.batch_mode` for why the storage
        is there and for the duplication
        [#612](https://github.com/aseeber/PyFiji/issues/612) removed.
        """
        from pyfiji.ij1 import macro

        return macro.is_batch_mode()

    # -- the batch-mode image table, Interpreter.java:52-55, :2182-2264 -------------------
    #: `:52` — `static Vector imageTable`, the images a `setBatchMode(true)` macro has
    #: `show()`n and which have no window. **Null and not empty when batch mode is off**,
    #: which is load-bearing three times: `addBatchModeImage` creates it lazily (`:2194`),
    #: `setBatchMode(false)` drops it (`:2185`), and every reader tests it before the flag's
    #: own value can matter.
    imageTable = None
    #: `:53` — `static Vector imageActivations`, the same images in **selection** order.
    #: `getLastBatchModeImage` prefers this list's tail over `imageTable`'s (`:2258-2261`),
    #: so a batch macro that selects an earlier image and then closes one gets the one it
    #: selected rather than the one it made last.
    imageActivations = None

    @staticmethod
    def set_batch_mode(b):
        """`setBatchMode(boolean)`, `Interpreter.java:2182-2186`.

            batchMode = b;
            if (b==false) imageTable = imageActivations = null;

        **Turning batch mode off throws the table away rather than draining it**, which is
        why `Functions.setBatchMode` has to display the images *before* it calls this
        (`Functions.java:3471-3473` is the other order for the one-image case and
        `:3495-3502` walks the table first). A caller that reversed the two would silently
        lose every window.
        """
        from pyfiji.ij1 import macro

        macro.batch_mode = b                                      # :2183
        if b is False:                                            # :2184
            Interpreter.imageTable = None                         # :2185
            Interpreter.imageActivations = None

    @staticmethod
    def set_temp_show_mode(b):
        """`setTempShowMode(boolean)`, `Interpreter.java:2165-2167` — the one-`show()`
        escape hatch `setBatchMode("show")` wraps a display in."""
        from pyfiji.ij1 import macro

        macro.temp_show_mode = b

    @staticmethod
    def add_batch_mode_image(imp):
        """`addBatchModeImage(ImagePlus)`, `Interpreter.java:2192-2198`.

            if (!batchMode || imp==null) return;
            if (imageTable==null) imageTable = new Vector();
            imageTable.add(imp);
            activateImage(imp);

        **The flag is tested and `tempShowMode` is not** — `:2193` reads the raw
        `batchMode` where `isBatchMode()` would have read the conjunction. So an image
        shown inside `setBatchMode("show")`'s two-statement window is displayed *and*
        re-added to the table, which is exactly what that arm wants: the image goes on
        screen and stays in the macro's list.

        **`add` and not a set**, so a double `show()` on one image puts it in twice;
        `activateImage` below is the one that de-duplicates, and only its own list.
        """
        from pyfiji.ij1 import macro

        if not macro.batch_mode or imp is None:                   # :2193
            return
        if Interpreter.imageTable is None:                        # :2194
            Interpreter.imageTable = []                           # :2195
        Interpreter.imageTable.append(imp)                        # :2196
        Interpreter.activate_image(imp)                           # :2197

    @staticmethod
    def remove_batch_mode_image(imp):
        """`removeBatchModeImage(ImagePlus)`, `Interpreter.java:2200-2209`.

            if (imageTable!=null && imp!=null) {
                int index = imageTable.indexOf(imp);
                if (index!=-1) {
                    imageTable.remove(index);
                    imageActivations.remove(imp);
                    WindowManager.setTempCurrentImage(getLastBatchModeImage());
                }
            }

        **`imageActivations` is dereferenced without a null test** (`:2205`) where every
        other reader in this block guards it. It cannot be null here in practice —
        `addBatchModeImage` is the only writer of `imageTable` and it calls
        `activateImage` on the next line, which creates the second list — so the asymmetry
        is safe and is ij1's, and a port that added the guard would be hiding the
        invariant rather than keeping it.

        `Vector.indexOf` and `Vector.remove(Object)` compare with `equals`, which
        `ImagePlus` does not override, so both are identity — and `list.index`/`remove`
        here use `__eq__`, which `ImagePlus` does not override either.
        """
        from pyfiji.ij1.window_manager import WindowManager

        if Interpreter.imageTable is not None and imp is not None:   # :2201
            if imp in Interpreter.imageTable:                     # :2202-2203
                Interpreter.imageTable.remove(imp)                # :2204
                Interpreter.imageActivations.remove(imp)          # :2205
                WindowManager.set_temp_current_image(             # :2206
                    Interpreter.get_last_batch_mode_image())

    @staticmethod
    def activate_image(imp):
        """`activateImage(ImagePlus)`, `Interpreter.java:2211-2218` — **move-to-end, not
        add.**

            if (imageTable!=null && imp!=null) {
                if (imageActivations==null) imageActivations = new Vector();
                imageActivations.remove(imp);
                imageActivations.add(imp);
            }

        The `remove` before the `add` is what makes this list a most-recently-selected
        order rather than a log, and `Vector.remove(Object)` on an absent element is a
        silent `false` — which is the normal case, since every image reaches here once
        from `addBatchModeImage` before it is ever selected. `list.remove` raises instead,
        so the membership test is what makes the two agree (`IJ.remove_event_listener`'s
        reason, in a second file).

        **Guarded on `imageTable` and not on the flag** (`:2212`), so a `selectWindow`
        outside batch mode is a no-op here because the table is null rather than because
        anything asked.
        """
        if Interpreter.imageTable is not None and imp is not None:   # :2212
            if Interpreter.imageActivations is None:              # :2213
                Interpreter.imageActivations = []                 # :2214
            if imp in Interpreter.imageActivations:               # :2215, Vector.remove
                Interpreter.imageActivations.remove(imp)
            Interpreter.imageActivations.append(imp)              # :2216

    @staticmethod
    def get_batch_mode_image_ids():
        """`getBatchModeImageIDs()`, `Interpreter.java:2220-2230` — **an empty array and
        never null**, which is the opposite of `WindowManager.getIDList`'s contract one
        call up and is why `:162` can concatenate the two without a test."""
        from pyfiji.ij1 import macro

        if not macro.batch_mode or Interpreter.imageTable is None:   # :2221-2222
            return []
        return [imp.id for imp in Interpreter.imageTable]         # :2223-2229

    @staticmethod
    def get_batch_mode_image_count():
        """`getBatchModeImageCount()`, `Interpreter.java:2232-2237`."""
        from pyfiji.ij1 import macro

        if not macro.batch_mode or Interpreter.imageTable is None:   # :2233-2234
            return 0
        return len(Interpreter.imageTable)                        # :2236

    @staticmethod
    def get_batch_mode_image(image_id):
        """`getBatchModeImage(int)`, `Interpreter.java:2239-2248` — by id, over the table."""
        from pyfiji.ij1 import macro

        if not macro.batch_mode or Interpreter.imageTable is None:   # :2240-2241
            return None
        for imp in Interpreter.imageTable:                        # :2242-2246
            if image_id == imp.id:
                return imp
        return None                                               # :2247

    @staticmethod
    def get_last_batch_mode_image():
        """`getLastBatchModeImage()`, `Interpreter.java:2250-2264` — **the activation
        list's tail, falling back to the table's.**

            if (!batchMode || imageTable==null) return null;
            ImagePlus imp2 = null;
            try {
                int size = imageTable.size();
                if (size==0) return null;
                if (imageActivations!=null && imageActivations.size()>0)
                    imp2 = (ImagePlus)imageActivations.get(imageActivations.size()-1);
                if (imp2==null) imp2 = (ImagePlus)imageTable.get(size-1);
            } catch(Exception e) { }
            return imp2;

        **The `catch(Exception e) {}` is empty and swallows the `return null` inside the
        `try`** — `:2257`'s `return null` is a normal exit and not an exception, so the
        catch only ever fires on an index race between two threads, and when it does the
        method answers `null` rather than throwing. Transcribed without the try: nothing
        here is concurrent, and a bare `except Exception: pass` around four statements
        would hide a real `AttributeError` in this port where it hides a race in ij1.
        """
        from pyfiji.ij1 import macro

        if not macro.batch_mode or Interpreter.imageTable is None:   # :2251-2252
            return None
        imp2 = None                                               # :2253
        size = len(Interpreter.imageTable)                        # :2255
        if size == 0:                                             # :2256
            return None                                           # :2257
        if Interpreter.imageActivations:                          # :2258
            imp2 = Interpreter.imageActivations[-1]               # :2259
        if imp2 is None:                                          # :2260
            imp2 = Interpreter.imageTable[size - 1]               # :2261
        return imp2                                               # :2263


def _parse_double(s: str | None, default: float = float("nan")) -> float:
    """`ij.util.Tools.parseDouble(String,double)` — `Double.parseDouble` with a default.

    Shares `variable._java_parse_double`'s grammar and its named divergences. Every call
    site in this module passes NaN (`:1202`, `:1629`) or takes the one-argument overload,
    whose default is also NaN — so the parameter exists for the signature rather than for
    a caller, and it is kept because a later built-in that wanted a different default
    would otherwise write a second parser.
    """
    from pyfiji.ij1.variable import _java_parse_double

    if s is None:
        return default
    return _java_parse_double(s)


def _to_lower_us(s: str) -> str:
    """`String.toLowerCase(Locale.US)`. Python's `str.lower` is locale-independent and
    agrees on everything but the handful of characters whose Unicode folding is
    multi-character; `Locale.US` is what ij1 asks for precisely to avoid a locale."""
    return s.lower()


def _to_upper_us(s: str) -> str:
    """`String.toUpperCase(Locale.US)`.

    **Not `str.upper()`**, which expands `ß` to `SS` and `ﬁ` to `FI` where Java's
    single-character mapping leaves `ß` alone. One character at a time is Java's rule.
    """
    return "".join(c.upper() if len(c.upper()) == 1 else c for c in s)


def _java_trim(s: str) -> str:
    """`String.trim()` — strips every character **at or below U+0020**, which is a
    different set from Python's `str.strip()`.

    `strip()` removes Unicode whitespace: U+00A0, U+2007 and the rest. `trim()` removes
    control characters Python keeps and keeps non-breaking spaces Python removes.
    """
    start, end = 0, len(s)
    while start < end and ord(s[start]) <= 0x20:
        start += 1
    while end > start and ord(s[end - 1]) <= 0x20:
        end -= 1
    return s[start:end]


def _compare_ignore_case(s1: str, s2: str) -> int:
    """`String.compareToIgnoreCase`, which is `CASE_INSENSITIVE_ORDER.compare`.

    Java's loop upper-cases **and then** lower-cases each character before comparing, and
    compares the first position where they differ; the leftover length is the answer when
    one string is a prefix of the other. `str.lower()` alone is not it — the double fold is
    what makes Turkish dotless i and the Kelvin sign compare the way Java says.
    """
    n = min(len(s1), len(s2))
    for i in range(n):
        c1, c2 = s1[i], s2[i]
        if c1 == c2:
            continue
        c1, c2 = c1.upper(), c2.upper()
        if c1 == c2:
            continue
        c1, c2 = c1.lower(), c2.lower()
        if c1 != c2:
            return ord(c1[0]) - ord(c2[0])
    return len(s1) - len(s2)
