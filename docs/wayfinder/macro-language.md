# The macro language, first slice

[#578](https://github.com/aseeber/PyFiji/issues/578). What `ij/macro/` turned out to be,
what `Process ▸ Math ▸ Macro...` actually needed out of it, and the six things that would
have been got wrong by reading rather than measuring.

Modules: `ij1/macro_constants.py`, `ij1/java_stream_tokenizer.py`, `ij1/tokenizer.py`,
`ij1/symbol.py`, `ij1/program.py`, `ij1/variable.py`, `ij1/macro_exception.py`,
`ij1/interpreter.py`, `ij1/functions.py`, `ij1/java_math.py`, `ij1/multi_line_label.py`.
Reference: `docs/wayfinder/macro-reference.tsv` and `macro-env.tsv`, driven by
`tools/macro_reference.js` and graded by `tools/macro_survey.py --compare`.

## 1. The refusal named the language and the row wanted a sixteenth of a fifth of it

`image_math.NOT_TRANSCRIBED["macro"]` read:

> ImageMath's macro arm (ImageMath.java:136-137) needs applyMacro (ImageMath.java:230-397),
> which runs ij.macro.Interpreter over every pixel with v, x, y, z, w, h, d and a bound per
> iteration — **the macro language, which PyFiji does not have**

Every clause true. `ij/macro/` is 11,587 lines and the sentence priced the row at all of
them. What the row needs is `Tokenizer` (293), `Program` (286), `Symbol` (37), `Variable`
(147), `MacroException` + `ReturnException` (24), about half of `Interpreter` (2,537) and
**sixteen of `Functions`' four hundred built-ins** — the twelve one-argument math
functions, the four two-argument ones, `getPixel`, `newArray` and four string members. The
other 384 refuse by their own names in `functions.py`, one message each, so a macro that
reaches one says which.

**That is a third kind of wrong refusal and the one no oracle here can catch.**
`image_math`'s table of three held all three kinds before this landing and they are worth
holding together:

| arg | the refusal said | and it was |
|---|---|---|
| `nan` (#518) | a field ADR 0007 put elsewhere | **not there** — `:179`'s latch reads the image's threshold |
| `gamma` (#556) | a slider the dialog lacks | **half** — three processor arithmetics were missing too |
| `macro` (#578) | the macro language | **the right name at the wrong granularity** |

`claim_audit` reads *which class a sentence names*; it has nothing to say about how much
of that class a row wants. The first two were found by re-reading the source, and the
third could only be found by building.

## 2. ij1's lexer owns no character loop, and three of its six configuration calls change
what a number is

`Tokenizer.java:19-26` builds a `java.io.StreamTokenizer` and changes six things about it;
everything after that is relabelling. So the macro language's lexical grammar **is**
`java/io/StreamTokenizer.java`, and `ij1/java_stream_tokenizer.py` is a transcription of
it at the bundled JRE's own build tag (`jdk8u322-b06`, fetched through `gh api` because
the JRE ships no `src.zip` and `curl` is refused at this loop's permission layer).

Read rather than fitted, which `docs/agents/measuring.md` §2 asks for and which this class
would have punished: **six well-formed expressions confirm any number of wrong readings.**

* `ordinaryChar('-')` takes the numeric bit off the minus, so every negative literal in
  the language is `getFactor`'s unary minus and not part of the token.
* `ordinaryChar('.')` takes it off the dot — and changes only `.5`, because
  `nextToken`'s number loop at `:594` tests `c == '.'` **literally** rather than through
  the syntax table. A transcription that moved the dot into the table would break every
  decimal literal, and no well-formed macro would say so.
* `whitespaceChars(128,255)` *clears* `CT_ALPHA` on 160..255, which the constructor had
  set — but a character at or above 256 is still alphabetic, because `:555` is
  `c < 256 ? ct[c] : CT_ALPHA` and the table is 256 long.

## 3. Every literal zero takes the hex look-ahead, and the only silent parse failure in the
language is in it

`Tokenizer.java:56-57` is `if (tokenValue==0.0) tokenValue = getHexConstant();` — not *if
the text was `0x`*. So `v=0;` reads one more token, finds a `;`, pushes it back and answers
0.0. The `zero` case of the reference's `tok` group is `v=0;w=0.0;h=0+1` for exactly that,
and the only way to get it wrong without noticing is to special-case the text.

And `Long.parseLong(s,16)` on `0xZZ` throws into `:210-212`, which pushes the word back and
answers 0.0 — so `v=0xZZ` is `v=0` followed by the identifier **`xZZ`**, with no error
anywhere. The `x` goes back with the rest of the word, which is the half a reading of
`:202-206` alone gets wrong: the push-back returns the token, not the substring.

## 4. THE DEFECT THE REFERENCE FOUND WAS A JAVA STRING CONCATENATION WITH A NULL

`Tokenizer.getToken:58-59`:

    else if (tryScientificNotation())
        ret += st.sval;

`sval` is **null** for one of the two exponent shapes. `1e3` lexes as the number 1.0
followed by the word `e3`, so `sval` is `"e3"`; `1.5e-3` lexes as 1.5, the word `e`, the
ordinary token `-`, and then the *number* 3 — and `nextToken`'s number arm clears `sval` at
`:531`. Java appends the four characters `null` and carries on. Python raises, the bare
`catch` at `:151` swallows it, and the token escapes as the raw `TT_NUMBER` of **-2**:
`v=1.5e-3` tokenizes to a `code[]` entry of 4094 that decodes to nothing at all.

`tokenString` is never read for a `NUMBER`, so the four characters do not matter and **the
absence of a throw** does. Caught by two cells of the `expr` group and by nothing else; the
value is right in both shapes of `1e3` and wrong in both shapes of `1.5e-3`.

## 5. The bitwise operators bind at multiplicative precedence

`getTerm:1599-1618` takes `*`, `/`, `%`, **and `&`, `|`, `^`, `<<`, `>>`**, where every
C-family language puts the last five below comparison. So `v=1+2&3` is `1+(2&3)` and
answers 3; a reader who assumed C answers 0. `prec_and` and `prec_shift` are the rows.

Above them sit the six comparisons (`getBooleanExpression`, non-associative) and `&&`/`||`
(`getLogicalExpression`), which are **right**-associative, evaluate both sides always, and
refuse anything that is not exactly 0 or 1 before combining them with an integer `&` or
`|`. There is no ternary and no comma operator.

Five more things in that grammar that a reading gets wrong and a row measures:

* **`round` is `Math.floor(arg + 0.5)`** (`Functions.java:415`), not `Math.round` and not
  Python's banker's rounding. `round(-2.5)` is **-2**. Three rules, and two of them agree
  on whichever case a spot check picks.
* **`(int)` saturates and never raises** (JLS 5.1.3): `1e18 & -1` is 2147483647 and
  `(0/0) & 255` is 0.
* **Java masks a shift distance to five bits**: `1<<33` is 2.
* **`%` follows the sign of the dividend**: `-10%3` is -1 where Python says 2, and `10%0`
  is NaN rather than a `ZeroDivisionError`.
* **String comparison is case-blind** — `compareToIgnoreCase` at `:1250` — so
  `("abc"=="ABC")` is 1.

## 6. `continue` works because nothing handles it

`doFor:637-643` catches `MacroException` and then tests `e.getType()==BREAK`. A `CONTINUE`
is therefore caught and **dropped**, and control falls through to the increment. A port
that gave `continue` a handler of its own would skip the increment and hang. The
`for_continue` row is `v=0; for (i=0;i<5;i++) { if (i==2) continue; v+=i; }` and ij1
answers 8.

Two siblings in the same shape: `doWhile:663` and `doDo:691` set `looseSyntax` false and
**never restore it**, where `doFor` saves and restores (`:593`, `:656`) — so every
statement after a `while` in the same program is parsed strictly. And `doDo` sets neither
`inLoop` nor `loopDepth`, so a `break` directly inside a `do`/`while` does nothing at all.

## 7. `PCStart = 23` is an index into a token stream, and nothing in ij1 checks it

`ImageMath.applyMacro:235-248` wraps the user's expression in

    var v,x,y,z,w,h,d,a;
    function dummy() {}
    <macro>;

and re-enters the interpreter at program counter 23 for every pixel. Seventeen tokens for
the `var` line (the keyword, eight names, seven commas, the semicolon) and six for the
dummy function. **Change a character of that wrapper and every pixel after the first runs
the wrong statement, with no error**, so `image_math.MACRO_WRAPPER` and `PC_START` live
beside each other and the reference's `tok` group has a `wrapper` case that is this exact
source.

The dummy function is not decoration: `Interpreter.run:90` is
`if (pgm.hasVars && pgm.hasFunctions) saveGlobals2(pgm)`, and only that call makes the
eight bindings **globals** — which is what `run(PCStart)`'s `topOfStack = topOfGlobals`
keeps and locals would lose.

## 8. `hasGetPixel` blanks every pixel outside the selection

`applyMacro:270-290` allocates a fresh output array when the macro mentions `getPixel`, so
that reads see the unmodified image; the loops write only the roi rectangle into it; and
`:290` copies the whole `w*h` array back. Everything outside the roi is therefore the fresh
array's **zero**. All four depth arms do it. Transcribed rather than tidied.

The same flag changes what an RGB pixel *is*: without it the macro runs three times per
pixel, once per channel byte; with it, once over the whole packed int (`:307-310`). Same
text, two meanings, decided by a word appearing anywhere in it.

## 9. The display range could not come back through the filter runner

`applyMacro:227` is `ip.resetMinAndMax()` and in ij1 that reaches the image for free:
`PlugInFilterRunner.processOneImage` hands the filter `imp.getProcessor()`, which **is**
the `ImagePlus`'s `ip` field, and `getDisplayRangeMin/Max` read off it. PyFiji's `Plane` is
a value and `_write_back` writes pixels.

Carrying the range in the runner was tried first and is recorded in
`plugin_filter_runner._write_back` as a ruling, because it cannot work in either form:

* **unconditionally** — it fires `set_display_range` for every filter, and that resets the
  threshold on three processors of four, so `Gamma...`'s cell went red (`img.thr` moved
  where the cell says it does not);
* **when the range differs** — `ByteProcessor.resetMinAndMax` is `setMinAndMax(0,255)`,
  which changes no range on an already-0..255 image and still clears the threshold at
  `:472`. `Macro...`'s specimen a is exactly that: `img.thr` moves and `img.dmin` does not.

So a filter that resets calls `imp.reset_min_and_max()` itself, and
`image_math._reset_image_min_and_max` is the worked example. **Three committed cells were
unreachable before it and two of them predate this ticket**: `Min...` and `Max...` carry
`img.dmin=61000; img.dmax=62294; img.thr=none` on specimen b and this port answered the
specimen's own 60000..65535 with the threshold standing. `_reset_unless_byte` had been
computing the right numbers since #307 and handing them to a `Plane` nobody read.

## 10. The row did not click until `MultiLineLabel` was built, and the language had nothing
to do with it

With the interpreter finished, `Process ▸ Math ▸ Macro...` still refused — in
`GenericDialog.layout`, on the newline in `getMacro:416`'s help text. `addMessage` picks
`ij.gui.MultiLineLabel` over `java.awt.Label` on `text.indexOf('\n')>=0` alone, and that
class had been a named absence since #167.

It is the only thing `GenericDialog` lays out that is **not** a native peer: a `Canvas`
whose `getPreferredSize` is eight lines of ij1's own arithmetic,
`max(min_width, max_width+12)` by `num_lines * fm.getHeight() + 12`. So what it needed was
two numbers — a `FontMetrics` height and a per-line advance — and neither is a peer's.
`tools/awt_dialog_peers.js` grew a `MultiLineLabel` section and a `FontMetrics` height
sweep; both are lock-free, because that instrument has always realised its `Frame` with
`pack()` and shown nothing.

Three things the measurement settled that reading would not have:

* **`StringTokenizer` skips empty tokens**, so `"a\nb\n"` is two lines and `"a\n\nb"` is
  two as well. `str.split("\n")` gives three and four, and each extra line is 16 px of
  height.
* **A bare `new MultiLineLabel(s)` reports 12×12 for every input**, because `measure()`
  returns early on a null font and runs from `addNotify()`. A measurement that forgot to
  add the component to a packed container would have looked perfectly consistent.
* **`FontMetrics.getHeight()` is not the peer row height**: 14,15,16,**18**,19,20,21
  against 21,22,23,24,24,25,27 over the same 10–16 px sweep. Both skip a value, in
  different places, so neither interpolates.

What is left is the absence the old refusal named *second*: `GridBagLayout`'s column-growth
pass, which `IJ.showMessageWithCancel`'s dialog reaches because it holds nothing but the
message. `tests/test_plugin_filter_runner.py` asserts that one now, where it asserted
`MultiLineLabel` before — **the first time anything has reached it**, because the first
refusal fired above the measurer gate and hid it.

## 11. The NaN sign bit is measured, declared and not reproduced

`Double.doubleToRawLongBits` of a NaN ij1 **generated** is `0xFFF8000000000000` — the sign
bit set — where `Double.NaN` the constant, `Math.abs` of a NaN and `10%0` are all
`0x7FF8000000000000`. Eight of the reference's eleven NaN rows are signed.

**Not reproduced, and not fitted either.** The eleven samples support no rule: `0/0` and
`sqrt(-1)` come from SSE and carry it, `10%0` goes through the runtime's `fmod` and does
not, and `Math.log`, `Math.asin`, `Math.acos` and `Math.pow` are library calls that carry
it anyway. Three plausible rules, none of which the eleven agree with — which is §2's
warning about fitting a grammar to six samples, met from the inside.

It is also **unobservable from inside the language**. A macro can look at a double four
ways — arithmetic, a comparison, an `(int)` cast, a string conversion — and all four are
blind to a NaN's sign. There is no `doubleToRawLongBits` built-in. So the only thing in
this repository that can see the difference is the reference that measured it, and
`macro_survey._agree` counts the eight apart and prints them rather than hiding them
behind an equality.

## 12. Two instrument defects the measurement found in itself

**Nashorn rendered a Java `Symbol` and measured itself.** The `tok` group's symbol cells
were first written as `sym.type + " " + sym.value + " " + sym.str` in JavaScript, which is
`docs/agents/measuring.md` §1's rule arriving at a reference rather than at a value: a
Java `double` of 50.0 came out `50` and a null `str` came out as the empty string, where
`Symbol.toString:33-35` writes `50.0` and `null`. 166 of the 839 `tok` cells moved when
the line became `table[j].toString()`, and no other cell did.

**A literal tab split a TSV row and the shorter value looked right.** The `strings` case
carries `u="tab\there"`, whose symbol holds a real tab; written raw it ended the fourth
column early and the reference read `tab`. The port answered `tab\there` and the
*reference* was wrong. Escaping now happens in `row()` and nowhere else, with
`macro_survey.unescape` as its one inverse.

## What is declared and not paid

* **`Interpreter.eval` and `reuseSymbolTable`**, which replaces `Program.systemTable` — so
  building `eval` means making `program.system_table` a cache again.
* **`runMacro(Program,int,String)` and `runBatchMacro`** — the entry points for a named
  macro in a macro *set* and for `Process ▸ Batch`.
* **The debugger, the error dialog and the Debug window, and the Escape-key abort
  protocol.** The error itself is built: `error()` raises `MacroError` where ij1 shows a
  `GenericDialog` and then throws.
* **Batch mode's image table.** The flag is built, the table is not, because every reader
  of it is a built-in this slice does not have.
* **384 of `Functions`' built-ins**, including the whole `PREDEFINED_FUNCTION` band (the
  104 statements that act on ImageJ) and the whole `VARIABLE_FUNCTION` band.
* **`getPixel`'s interpolating and one-argument arms**, which want
  `ImageProcessor.getPixelInterpolated` and a `ColorProcessor` index form.
* **`applyMacro`'s signed-16-bit arm** (`:333-347`), which reads through `getPixelValue`
  and writes through `putPixelValue`; `image_processor` has the first and not the second.
* **`GridBagLayout`'s column-growth pass** — see §10, and it is now the only thing between
  `IJ.showMessageWithCancel` and a laid-out window.
* **The other eight labels on `ij.macro.Interpreter`.** Re-read, each with what it now
  waits on, in the issue's own comment: all eight want built-ins from the
  `PREDEFINED_FUNCTION` or `STRING_FUNCTION` bands rather than more of the core. (Three of
  the eight are discharged by the second slice below, and the re-read of a fourth turned out
  to have been wrong from the day it was written — §19.)

---

# The macro language, second slice: a macro inside the jar

[#586](https://github.com/aseeber/PyFiji/issues/586). `Image ▸ Color ▸ Invert LUTs` is
one statement — `IJ.runMacroFile("ij.jar:InvertAllLuts", null)` — and what it needed was a
reader for a class-loader resource, eight built-ins, and three argument shapes the core had
never parsed. `Plugins ▸ Macros ▸ Run...` came with it, unasked.

Modules added or changed: `ij1/macro_runner.py`, `ij1/functions.py`,
`ij1/macro_constants.py`, `ij1/ij.py`, `ij1/simple_commands.py`,
`src/pyfiji/ij1/macros/InvertAllLuts.txt`. Reference: the `jar`, `builtin` and `lut` groups
of `docs/wayfinder/macro-reference.tsv`.

## 13. `Property.set(...)` as a statement should not work, and the Java is why

Read down the path and it ends in an error. `Interpreter.doStatement:327-339` sends a
statement that begins with a `VARIABLE_FUNCTION` through the **print** arm — `putTokenBack;
inPrint = true; getString()` — so it reaches `getStringTerm:1521`. `Property.set` is not in
`Functions.isStringFunction`'s `PROPERTY` list, so `isString(pc)` is false and the arm taken
is `putTokenBack(); toString(getStringExpression())`, which descends through `getTerm` into
`getFactor:1647`:

    case VARIABLE_FUNCTION:
        v = func.getVariableFunction(pgm.table[tokenAddress].type);
        if (v==null)
            error("No return value");

and `doProperty:8231-8237` ends `imp.setProp(key, value); return null;`.

So `macros/InvertAllLuts.txt` should stop at its own line 35 with a *Macro Error* dialog,
on four of the six arms of its mode switch — including the one both ADR 0014 specimens take.
It does not, and **the committed cell cannot say so either way**: `command-effects.tsv:169`
records `img.prop=none` for a click that writes a property, because `ImagePlus` has two
property maps and `command_effects.js:1763` reads the other one (§15).

What saves it is one statement two methods away. `Functions.getVariableFunction:324-325` is

    if (var==null)
        var = new Variable(Double.NaN);

so no caller ever sees the null, and `doStatement:337`'s `!s.equals("NaN")` then drops the
result unlogged. A void member of a `VARIABLE_FUNCTION` is legal **because of a defensive
line in the dispatcher**, not because the grammar allows it — and the same shape one band
over is why `Stack.setChannel(1);` is a legal statement: every arm of `doStack` that acts
returns `Double.NaN`.

Settled by measurement (`macro-reference.tsv`'s `builtin:prop_set_is_nan`) after reading the
source gave the wrong answer. This is the clearest case this port has had of
`docs/agents/measuring.md`'s first rule: the source is not the behaviour, and a five-method
path through a 2,500-line class is exactly where that bites.

## 14. The flag `updateDisplay()` reads is set by its own `case` label

`Functions.updateDisplay:1087-1093` is guarded by `updateNeeded`, and `setLut:2040` clears
it. So the `updateDisplay()` on the last line of the macro this row runs — the statement
whose name says it is what makes the change visible — reads as a no-op.

It is not, because only the **third** of the three statements under `case UPDATE_DISPLAY` is
the method:

    case UPDATE_DISPLAY: interp.getParens(); updateNeeded=true; updateDisplay(); break;

The parentheses are eaten there too, which is why the method parses nothing. What the flag
is really for is the *other* caller: `Interpreter.finishUp:2067` calls `updateDisplay()` on
every macro's way out, and the flag is what stops that redrawing a window `setLut` has
already redrawn.

A reader who followed the method and not the label would state the opposite, and nothing
about the method says to look. Two built-ins in this slice have behaviour in the `case`
label rather than the body; the other is `UPDATE_DISPLAY`'s neighbour pattern throughout
`doFunction`, so it is worth reading the label for every built-in and not only for this one.

## 15. `ImagePlus` has two property maps and the committed cell reads the wrong one

`setProp`/`getProp` write `imageProperties` (`ImagePlus.java:1525-1534`), reached by
`Property.set`/`Property.get`. `setProperty`/`getProperty` write `properties`. And
`command_effects.js:1763`'s `img.prop` is `imp.getProperties()`, which is the **second**.

So `command-effects.tsv:169` records `img.prop=none` for a click whose last act before
`updateDisplay()` is `Property.set("CompositeProjection", "Invert")`. A port that wrote the
other map would reproduce the cell exactly and be wrong on the next click — and would have
no way to find out, because a cell is one click and this macro is a **toggle** whose second
pass reads what the first wrote.

That is why `macro-reference.tsv` has a `lut` group: it drives the row twice on ij1 and
records `lut.twice` and `prop.twice`, which the committed cell cannot reach. The second
click restores the grey ramp exactly (`256:f3a25aa9`) and writes `Sum`.

**The general form is worth more than the incident**, and it is #570's `static-writers.tsv`
finding in a new place: a cell derived from one accessor is blind to every state the class
keeps behind a *different* accessor of almost the same name, and the rows that write through
the quiet one are the rows whose cells look smallest.

## 16. ij1 reads its own shipped macro through the wrong charset

`macros/InvertAllLuts.txt` is 2,279 bytes in `ij-1.54p.jar` and is stored as **UTF-8** — its
one non-ASCII character, in a contributor's name on line 6, is the two bytes `C3 A1`.
`Macro_Runner.java:221` reads the resource with `new InputStreamReader(is)`, the platform
default charset, which on the fidelity target is `Cp1252`. So where the author wrote one
character at `U+00E1`, ij1's tokenizer receives two — `U+00C3` then `U+00A1`.

**Written as code points and not as the characters**, which is not fastidiousness:
`tests/test_window_census.py::test_no_tracked_file_carries_double_encoded_text` sweeps
every tracked file for exactly that pair, and the first draft of this section put it in
and went red. A document describing mojibake is indistinguishable, to a byte sweep, from
a document that *is* mojibake — which is the `silent_arms` marker trap and
`claim_audit`'s form trap a third time in one landing, and the third instrument to catch
this ticket writing an example where it meant a name. §19's last paragraph is the rule.

It does not matter, and the reason it does not matter is the whole of the finding: the
characters are inside a `//` comment, so `Tokenizer` discards them before the first token.
`macro-reference.tsv`'s `jar` group records **both** digests for each of the four macros ij1
ships that back a menu row — `sha8` over the resource's bytes and `utf8sha8` over ij1's
decoded characters re-encoded — and they differ for `InvertAllLuts` and agree for the other
three, which are pure ASCII. That pair is what makes the port's own choice checkable:
PyFiji commits the **bytes** and decodes them as UTF-8 (`macro_runner.MACRO_CHARSET`), so it
gets the name right where ij1 gets it wrong, and `.gitattributes` keeps git out of the
bytes the way it does for `IJ_Props.txt`.

## 17. A double narrowed to a palette byte saturates, and two of five values say so

`setLut:2032` is `r[i] = (byte)reds[i]`, and JLS 5.1.3 makes that **two** conversions:
double to `int`, which rounds toward zero and *saturates* at the `int` ends, and `int` to
`byte`, which keeps the low eight bits. The five measured values are
`macro-reference.tsv`'s `builtin:setlut_cast` and `setlut_cast5`:

| macro writes | `(int)` | low byte | palette holds |
|---|---|---|---|
| `255.9` | 255 | `0xFF` | 255 |
| `256` | 256 | `0x00` | 0 |
| `-1` | -1 | `0xFF` | 255 |
| `0.9` | 0 | `0x00` | 0 |
| `1e10` | `0x7FFFFFFF` | `0xFF` | **255** |
| `-1e10` | `0x80000000` | `0x00` | **0** |

A modulo, a clamp or Python's own `int()` each give the same answer for the last two; Java
gives opposite ones. Nothing in `macros/InvertAllLuts.txt` produces a value outside 0..255,
so no committed cell can separate the four rules — which is what the `builtin` group is for.

## 18. `requires("1.6")` fails on 1.54p

`IJ.versionLessThan:1238` is `ImageJ.VERSION.compareTo(version)<0` — a **string**
comparison. `"1.54p"` loses to `"1.6"` at index two, where `'5' < '6'`, and the `4` is never
read. The macro this row runs asks for `1.53o` and passes for the same character-by-character
reason, not because 53 is less than 54.

A port that parsed the version into numbers would get the second case backwards and the
first one right, which is the order a spot check samples in. `requires` then sets
`interp.done` and **does not raise**, so the macro stops where it stands with everything it
has already done left standing — `builtin:req_ten` comes back with `v` unset.

## 19. A refusal was paid by a commit that opened neither module

`Plugins ▸ Macros ▸ Run...` refused on `ij.macro.Interpreter` from #70, and #578 built the
interpreter. From that commit until this one, **`ij1/macro_runner.py`'s refusal named a
class the tree had** — a reachable refusal whose reason was false — and no instrument here
could notice. `claim_audit` resolves *which class* a sentence names and has no opinion on
whether it is still missing; `command_survey` reads the table rather than the sentence; and
the row's cell is `-` on both specimens, so even a drive would have said nothing.

This is #580's finding with the sign reversed. There an *unreachable* arm went live when
something else landed; here a *reachable* refusal was paid, and the only instrument that
found it was this ticket's own obligation to re-read every label on the name it was
emptying. **The acceptance criterion is the oracle**, which is an uncomfortable thing to
have to write down.

It also made **three** of this ticket's own paragraphs into `claim_audit` findings, because
that sweep reads a **form** and not a tense: a sentence describing a wait in the past
perfect matches the same predicate as one asserting it in the present. Two were in
`macro_runner.py` and `simple_commands.py` and are worded around it, as #579's had to be —
and the third was *this paragraph*, whose first draft spelled the idiom in the course of
explaining it. That is the `silent_arms` marker trap one level further in than #579 found
it: there a ledger comment used the sweep's own two words, here a **findings document**
used the sweep's own grammar while documenting the sweep. The rule is the same and is worth
stating in the general: a paragraph whose subject is a pattern will reach for the pattern,
so write the subject by *name* and never by *example*.

## 20. Eight built-ins, three argument shapes, and the shapes were the work

`requires`, `getDimensions`, `getLut`, `setLut`, `updateDisplay`, `is`, `Stack` and
`Property` — twelve symbols in the macro, of which four were already built. What they needed
that the core had not got is the **argument grammar**:

* `getVariable` (`:537-551`) — the **out-parameter**. `getDimensions(w,h,c,s,f)` does not
  take five expressions, it takes five *names*, and a name the macro has never used is
  pushed on the spot. `a[3]` is legal here too, bounds-checked against the array's logical
  size.
* `getArrayVariable` (`:570-578`) — the same thing minus the index arm, because
  `getLut(r,g,b)` *replaces* each array rather than writing into one.
* `getArray`/`getNumericArray` (`:597-650`) — the read side, with the logical-size
  truncation that makes an expandable array answer with its elements rather than its slots.

Five of the eight built-ins use nothing else. `functions.BUILT_IDS` is the declaration of
which ids this port dispatches, checked against the five `if` chains in both directions by
`tests/test_macro_language.py` — the chains reach `_refuse` before touching the interpreter,
which is what makes the two-way test one loop over the whole symbol table.

## 21. The three sentences left are derived from the jar

`Display LUTs`, `Measure Stack...` and `Search...` each name the built-ins their macro wants
and this port has not. (**One, not three, since #596 paid `Measure Stack...`'s bill and #604
paid `Search...`'s** — see §27 and §28. The paragraph is left in its original tense because
what it is about is the derivation and not the count.) That list is a count of `BUILT_IDS`,
so it goes stale on any ticket that lands a built-in — and the ticket that lands one has no
reason to open `ij1/simple_commands.py`. `tests/test_macro_language.py` therefore tokenizes
each `macros/*.txt` out of `ij-1.54p.jar`, partitions its function symbols against `BUILT_IDS`,
and asserts each sentence names exactly the difference and nothing extra.

Fifteen, ten and fourteen, against this row's zero. **That is why this row was the landing
row and nothing in the tree could have said so**: all four share one mechanism name, and a
queue keyed by label has no field for how much of a mechanism a row wants. #579's entry made
the same point about one name holding two labels whose bills were four orders of magnitude
apart; this is the same gap with the bills in the same units and still a factor of infinity,
because one of them is zero.

## What is declared and not paid

* **`run(command, options)`** — `Functions.doRun:692-707`, the edge from the macro language
  to `ij1/executer.py` and `ij.Macro`'s options protocol. `Display LUTs` and
  `Measure Stack...` both want it, and it is the largest single item left in this class.
* **`Stack`'s other twenty-four members** and **`Property.setList`**, named one by one in
  `Functions.STACK_MEMBERS_ABSENT` and `PROPERTY_MEMBERS` so a macro reaching one says which.
* **`CompositeImage.getChannelLut` and `setChannelLut`** — the composite arms of `getLut`
  (`:1994-1995`) and `setLut` (`:2036-2037`). Both ADR 0014 specimens are plain stacks, so
  this row takes neither; a composite image reaching `Invert LUTs` raises by name.
* **`is("caps lock")`**, which reads `Toolkit.getLockingKeyState`, and `is("global")`, which
  reads a static `ImagePlus` has and this port has not — the second is *answered* `false`
  rather than refused, because `image_plus.copy_scale` and `slicer.py:370` already read it
  that way and the reference agrees.
* **`Interpreter.runBatchMacro` (`:195-205`)** — what `Process ▸ Batch`'s two rows actually
  want, and a different contract from `run(String,String)` rather than a longer one: it sets
  `batchMacro`, which makes `finishUp:2065-2066` capture the current image and hand it back
  as the macro's output.
* **`Macro_Runner.runMacroFromJar`** (the plugins-folder half) and the four script engines.
* **`setThreshold`/`getThreshold`**, which is why `builtin:setlut_clears_threshold` is
  measured and gated: the only way to ask a macro about a threshold is a built-in outside
  this slice.

# The macro language, third slice: ten built-ins and a row that measures

[#596](https://github.com/aseeber/PyFiji/issues/596). `Image ▸ Stacks ▸ Measure Stack...` is
one statement — `IJ.runMacroFile("ij.jar:MeasureStack", null)` — behind 121 lines of macro
that call ten built-ins this port did not have: `run`, `exit`, `getVoxelSize`, `nSlices`,
`setSlice`, `saveSettings`, `restoreSettings`, `setOption`, `Dialog` and `Table`. The row
reproduces `command-effects.tsv:190` on both specimens, digest included.

Modules changed: `ij1/functions.py`, `ij1/macro_constants.py`, `ij1/interpreter.py`,
`ij1/macro_runner.py`, `ij1/analyzer.py`, `ij1/results_table.py`, `ij1/simple_commands.py`,
`src/pyfiji/ij1/macros/MeasureStack.txt`. No new reference: this row is graded against a cell
a running Fiji recorded before any of this existed.

## 22. Three arms of this port had never run and all three were documented as built

`Interpreter.undefined:2026-2041` is how a one-word macro naming a menu command works —
`Close_All` as a whole program. The transcription called `executer.is_registered` and
`IJ.run`, and **neither exists in this tree**: the first was never written, and the second is
`executer.run`, whose own docstring says so in its first line. So every macro of that shape
raised `AttributeError` out of the language rather than running the command.

`Analyzer.saveResults`' `STACK_POSITION` block (`Analyzer.java:659-690`) called two more.
`:661-662` called `imp.is_composite()`, which is not a method of this port's `ImagePlus`: ADR
0007 makes composite a flag and `imp.composite` is the field. `:663` called
`imp.convert_index_to_position`, where this port named the inverse pair `get_stack_index` and
`position_from_index`.

**None is findable by any instrument in the tree, and for three different reasons.** The first
arm ends in a *statement* and not a `raise`, so `claim_audit`'s whole-body walk never looks at
it and `port_barrier` reads the function as built. The second sits behind a measurement bit
that had no door until `setOption("Stack position", true)` existed — no row of the 1,069 turns
that bit on, and the macro language is the only thing in ij1 that can. **The third survived
even once that door was open**, because `Executer.run` catches `Throwable` as ij1's does: the
`AttributeError` one line below the one just fixed produced a measurement with its `Ch` and
`Frame` columns silently missing rather than a traceback, and only a test asserting those
columns could say so.

So: **what finds a dead arm is a row that needs it.** All three were written by tickets that
read the Java correctly and spelled a Python name that was never called. A transcription whose
correctness is checked by reading is checked once; a transcription under a row is checked on
every run. A fourth of the same shape was in this slice's own first draft —
`imp.set_open_as_hyperstack` in `setOption` — and what caught it was the same thing: a test
that drives all forty-one arms of that chain (§24).

## 23. A committed `rt=` cell written one measurement at a time needs a Results window

`Analyzer.displayResults:851-858` compares `rt.size()` with the Results panel's line count and
deletes every row past it — ij1 repairing a table the particle analyzer wrote behind the
window's back. With no panel the count is 0, so `counter > lineCount + 1` is `2 > 1` on the
second measurement and a windowless PyFiji answers `rtn=1` for seventeen of them.

`ij1/analyzer.py` has said so since #508 and called it *ij1's behaviour and not a shortfall*,
which is right and was never testable. **The reason is not that the asserted cells were
one-row ones** — a draft of this section said that and the tree refutes it: `Summarize`'s is
`rtn=6` and `Image to Results`' is `rtn=16`, both asserted and neither needing a window. It is
that `display_results` has exactly one caller here, `Analyzer.run:111-114` — one call per
*click* — and `summarize` and `ResultsTable`'s own loaders are not it. So what the repair bites
is a table whose rows arrive **one measurement at a time**, and the first asserted cell written
by more than one call of `display_results` is this one's seventeen. Hence the first test in the
tree that has to install `text_window.show_listener` and take the `app` fixture.

With the window open the first measurement also reaches
`ResultsTable.update(int,ImagePlus,Roi)`, which `analyzer.NOT_TRANSCRIBED["update"]` had named
absent — and **two of that sentence's three figures were wrong**. It cited
`ResultsTable.java:1445-1527` and called the method *eighty lines*; it is `:1135-1172` and
thirty-eight, and `:1445` is `toString`. A line range in prose about a class this port does
not transcribe has no oracle anywhere in this repository, so it was wrong from the day it was
written and nothing could have said so.

The method is worth reading for what it does rather than its length: it builds a second table,
measures a **1x1 black image** into it, and copies the *shape* of the result — column by
column, creating what the new option word fills and dropping what it does not. That is how the
seeded `X`/`Y` columns leave and `Area,Mean,Min,Max,Slice` arrive. ij1 asks *which columns
would this word produce?* by the only means it has: running a measurement and looking.

## 24. `Functions.setOption`'s chain must be transcribed in ij1's order

Three of its arms are prefixes of each other: `"show all"` (`startsWith`, `:4718`),
`"showrowindexes"` (`equals`, `:4752`) and `"show"` (`startsWith`, `:4754`). Of the chain's
forty-one arms this port takes fourteen and declines twenty-seven.

The obvious arrangement is a table of the declined arms checked before or after the built
chain. **Both are wrong**, and the first draft of this slice did the second: a table checked
after the built arms sends `setOption("show all", ...)` past `"show"`'s `startsWith` and into
`Analyzer.setOption`, silently. Nothing in the language can tell, because the only observable
is a measurement bit that was not set.

So the declined arms raise *in place*, one `elif` each, in ij1's own order, and
`Functions.OPTIONS_ABSENT` is a declaration of which they are rather than the mechanism that
refuses them. `STACK_MEMBERS_ABSENT`'s arrangement with one thing added: there, order did not
matter and the table could have been the mechanism.

## 25. `getUnits()` and not `getUnit()`, and the whole `Table` block turns on it

`Functions.getVoxelSize:1917` is `unit.setString(cal.getUnits())` — the **volume** unit.
`macros/MeasureStack.txt:17` is `if (unit!="pixels")`, and `Calibration.getUnit()` answers
`"pixel"` where `getUnits()` answers `"pixels"`. A port that read the singular would take the
`Table.setColumn` branch on every uncalibrated stack, and both ADR 0014 specimens are
uncalibrated — so the row would have reached a refusal rather than its cell, and the symptom
would have pointed at `Table` rather than at one `s`.

## 26. One edge put every refusal in the tree behind the macro language

`port_barrier`'s census moved 880/1095/1 → 881/1111/1, seventeen methods arriving and sixteen
of them reading `refuses`. That is not a slice that built nothing. `Functions.do_run` is four
statements and the fourth is `executer.run_with_options` — so **every `NotTranscribed` in the
package is now reachable from the macro language**, and the barrier's question (*is any
refusal reachable from here?*) has one permanent answer for `run` until the last menu row is
built.

The one method that scored `built` is `_settings_pairs`, a data table. The census scored the
declaration and not the ten built-ins beside it, which is the sharpest statement yet of what
that column measures: reachability, not work. Read beside #592's finding — that one measured
the size of the population *outside* the census, this one measures how little the inside says
about the work done within it.

## 27. The bills of the two rows left shrank without either being touched

`macros/Search.txt`'s bill re-reads 14 → **12** and `macros/ShowAllLuts.txt`'s 15 → **12**,
because `run`, `exit`, `saveSettings` and `restoreSettings` are on more than one list. So
paying the cheapest row made the next two cheaper, by an amount no table in this tree records:
the mechanism queue counts labels, `MENU_GAPS` counts sentences, and the only thing that knows
a bill is `tests/test_macro_language.py` re-tokenizing the jar on every run.

§21 read the four bills as *fifteen, ten and fourteen against this row's zero* and concluded
that a queue keyed by label has no field for how much of a mechanism a row wants. The
correction this slice adds is that there is no field for how much of it **another row already
paid**, either — and that one cannot be added, because it is not a property of either row.

## What is declared and not paid

* **`Dialog`'s other twenty-two members and `Table`'s other twenty-nine**, named in
  `Functions.DIALOG_MEMBERS_ABSENT` and `TABLE_MEMBERS_ABSENT`. `Table.setColumn` is the one
  of the fifty a row of this port can reach — `macros/MeasureStack.txt:21`, on a *calibrated*
  stack — and it wants `ResultsTable.setColumn`, which `ij1/results_table.py` names absent.
  Neither ADR 0014 specimen is calibrated, so no committed cell reaches it.
* **Seventeen of `saveSettings`' thirty-four statics**, `Functions.SETTINGS_ABSENT`. Eleven
  are `Prefs` flags this port has no field for, two are `Toolbar`'s colours (module constants
  here with no setter), and `ColorProcessor.getWeightingFactors` is the missing half of a pair
  whose setter exists. A field this port cannot read is not restored either, so the pair stays
  symmetric rather than half-applied.
* **Twenty-seven of `setOption`'s forty-one arms**, `Functions.OPTIONS_ABSENT` — see §24 for
  why they raise in place.
* **`Functions.getRT`'s front-window arm** (`:7637-7660`), which asks
  `WindowManager.getFrontWindow()` for a `TextWindow` and that window for its table. This
  port's text windows carry no `ResultsTable`; every built `Table` member passes a null title,
  so the arm that answers is always the `"Results"` one.
* **`Interpreter.runBatchMacro` (`:195-205`)**, unchanged by this slice and still what
  `Process ▸ Batch`'s two rows want. `BatchProcessor.runMacro:238-253` calls a different entry
  point with its own flag and its own `finishUp` capture, so it is a slice of its own rather
  than the tail of this one.
* **`Dialog.createNonBlocking`**, which wants `ij.gui.NonBlockingGenericDialog`.
* **`resetImage` and the `defaultImp`/`defaultIP` cache**, which `doRun`, `setSlice` and four
  other built-ins call and this class does not keep; and **`IJ.setKeyUp(IJ.ALL_KEYS)`** with
  `shiftKeyDown`/`altKeyDown`, whose only writer is the refused `setKeyDown` — a field no door
  can make non-default cannot need clearing.

## 28. The fourth slice: one bill paid whole, and a name is a global resource

[#604](https://github.com/aseeber/PyFiji/issues/604) built `macros/Search.txt`'s twelve
built-ins and `Plugins ▸ Utilities ▸ Search...` runs. `ij.macro.Interpreter` is down to
three labels, and the one macro row left on it is `Display LUTs`.

**The row's committed cell records nothing at all, two different arms produce it, and
the `ms` belongs to neither.** `command-effects.tsv:392` is `-` on both specimens with
`ms` of 2087 and 3273, against this class's median of about 170.
`docs/wayfinder/simple-commands.md` read that as *work done inside a subsystem the
instrument does not observe* and called it an instrument gap. It is not that, and it is
also not the obvious alternative.

`Search.txt:33` is `Dialog.show()`, and what that does depends on whether the caller set
macro options. [#502](https://github.com/aseeber/PyFiji/issues/502)'s §0 — in
`column-growth-rows.md` — established that `tools/command_effects.js:2334` drives **every**
row through `IJ.run(label, options)`, so `showDialog` takes `GenericDialog.java:1509-1512`,
`dispose(); return;`, and the macro runs **on**. It then stops four lines later, by one
character: `addStringField("_", …)` saves the empty label, so `Macro.getValue` searches the
options string for a bare `=`; `path=<tmp>/o.tif` has one; `Macro.java:121-124` requires
that a key not be preceded by a letter, `h` is one, no second `=` exists, and the default
comes back. `str` is `""` and `:38-39` is `exit("Search string is empty")`. Had that guard
not been there, this row would have walked the whole macros and plugins tree looking for a
path — which is the reading the `ms` would support, and the only one that does.

On the other arm — a click, no options — the dialog is shown and a cancel throws
`MACRO_CANCELED` at `:33`. **Both arms leave every watched key alone, which is why the cell
cannot tell them apart**, and both are driven here. The timing is left as an open reading:
`:39` does not account for two to three seconds, a dismissed dialog would, and #502's
ruling says there was no dialog. Settling it needs the reference re-driven.

So the row is built on three graders: the cell as a difference of two 29-key snapshots on
**each** arm, the dialog's seven cells and four insets, and a drive of the OK path over a
scratch folder that nothing in the reference can see.

**And a click reaches none of them.** This dialog's two-line `addMessage` spans both
columns and wants more width than they give, so `generic_dialog.arrange_grid` refuses with
`GridBagLayout`'s column-growth pass — the wall #502 found seven labels behind and gating
**none** of them, because it stands in front of a click and every committed cell is a
macro-arm cell. `Search...` is a further label in that position and a **sharper** one than
the seven: for `FFT Options...` or `Reduce Dimensionality...` the dialog is a step on the
way to work, and here the dialog is the whole row. The ruling is #502's and is not
reopened; what this ticket adds is that it now covers a row whose click yields a refusal
and nothing else, and `tests/test_search_row.py` asserts that refusal directly so the fact
is checked rather than implied.

**Four `setInsets` calls land where a statement order puts them.**
`GenericDialog.addRadioButtonGroup:712` reads `getInsets(5, 10, 0, 0)` — which consumes a
pending `setInsets` — *before* its label arm, and `:717` then issues a `setInsets` of its
own for the label it is about to add. Read `:712` after the `addMessage` instead, which is
the natural way to write it, and the label and the group swap top insets and the group
moves ten pixels left. `Search.txt:26`'s `Dialog.setInsets(2,20,0)` is the call that makes
it observable. A labelled radio group also adds **two** cells and not one.

**One number could not be measured and is named rather than guessed.**
`docs/wayfinder/awt-peer-metrics.tsv` sweeps `new Checkbox(label)`; ij1's radio buttons are
`new Checkbox(label, cg, state)`, which the Windows peer draws round. Whether the two
preferred sizes agree is unknown here, `generic_dialog.radio_button_size` assumes they do
and says so, and nothing in this tree grades it — this row's cell carries no geometry. One
`sweep:CheckboxGrouped` row in `tools/awt_dialog_peers.js`, re-run under `jjs` (neither
lock), settles it; `tests/test_search_row.py` fails the day somebody adds that row, so the
assumption cannot be retired quietly.

**The slice is fifteen ids and the bill was twelve.** `startsWith`, `getDir` and `write`
each share an ij1 `case` with a billed name (`Functions.java:225`, `:263`, `:105`), so
building the billed one builds them and leaving them out would invent a distinction ij1
does not make. A slice is never the size of the bill it pays, and the gap is a property of
ij1's `switch`.

**And the two remaining bills had no name in common.** §27 found `Search`'s and
`ShowAllLuts`' bills shrinking together because four names were on both lists. They are now
disjoint: `Search`'s twelve were the file built-ins and `ShowAllLuts`' twelve are the
drawing, so this slice paid twelve of one and **none** of the other and `Display LUTs` is
still at twelve. §27's correction — *there is no field for how much of a mechanism another
row already paid* — gets its control here: the overlap between two macros' bills is a
property of the macros, and a reader predicting the next payment from the last one has no
rule to use.

**The port's variable scoping is ij1's, and `Search.txt` depends on the half that looks
wrong.** `Interpreter.lookupVariable():1900-1917` scans the **whole** stack for a read,
where `lookupLocalVariable:1823-1841` stops at `startOfLocals` for a write. So a function
reads an outer local and writes a new one of its own, which is why `searchName` can read
`find`'s `dir` parameter and why `showMessageInHeader`'s `firstLine = false` does not stick.
`macro-reference.tsv`'s `pgm scope` row measured the write half; the read half is this
port's two transcribed lookups agreeing with ij1's two.

**A name is a global resource in `port_barrier`'s resolver.** This landing flipped **25**
methods `built` -> `refuses` — the largest flip that census has recorded, against #597's
four — and not one of them is a new refusal in the product. `IJ.showStatus(s)` parses as
`attr:loose`, `_by_name` answers every `def show_status` in the package, and
`Functions.show_status` is now one of them. Six of the fifteen new names already existed
over 23 earlier definitions (`get_directory` 8, `show_progress` 7, `split` 3,
`open_as_string` 2, `show_status` 2, `parse_int` 1), and dropping the fifteen new defs out
of `by_name` restores all 25. The names are ij1's and are not negotiable, so **transcribing
a class whose methods are generic verbs re-colours unrelated callers**, by an amount that
is a property of how common the verb is.

**Two prose counts disagreed with green pins, in two files, found by reading rather than
by any ratchet.** `ij1/simple_commands.py` said *seven* `MENU_GAPS` entries over a table of
six, stale since #598; `tools/command_survey.py`'s mechanism pane said *one of these sits
at two paths* when `tests/test_roi_defaults.py` has asserted that set empty since #539, 65
tickets. In both cases the pin went red on the landing that moved the number, was moved,
and the sentence beside it was not. The lesson is narrower than *derive it*: **a prose
number that cites its oracle is still not checked by it**, and the repair is either to
stop stating the number or to make a test read the sentence.

## What is declared and not paid

* **`Display LUTs`' twelve** — `drawString`, `getList`, `makeRectangle`, `newImage`,
  `rename`, `selectWindow`, `setBackgroundColor`, `setBatchMode`, `setColor`, `setFont`,
  `setForegroundColor`, `setJustification` — re-derived and unchanged by this slice.
  Its cell (`:174`) wants a 1032x600 RGB montage at `img.px=98180154`, a clipboard digest
  and a window position, so it also wants `Copy`, `Paste`, `Add Slice`, `Clear`,
  `Canvas Size...` and `Make Montage...` to be right.
* **`Functions.showProgress`'s `showInBatchMode` flag.** Both ij1 arms call
  `progressBar.show(x, true)` and `IJ.showProgress` passes `false`; this port has no door
  that carries the flag, so the two agree except under `setBatchMode(true)` —
  which `Search.txt` never sets and `ShowAllLuts.txt:6` does.
* **`IJ.protectStatusBar` and `statusBarThread`**, so `showStatus("!...")` refuses by name.
* **`Dialog`'s other sixteen members** and **`File`'s other thirty**, named in
  `Functions.DIALOG_MEMBERS_ABSENT`, `FILE_MEMBERS_ABSENT`, `FILE_PREFIXES_ABSENT` and
  `FILE_MEMBERS_ABSENT2`, each graded against `Functions.java` itself.
* **`print("[Title]", s)`** (`printToWindow`, `:3694-3730`) and **`print("~0~", s)`**
  (the `File.open` writer), which are two of `print`'s four arms and reach different ij1
  code from the Log arm.
* **`IJ.openAsString`'s empty-path chooser** (`IJ.java:2224-2229`), unreachable from any
  caller in this tree.


# The macro language, fifth slice: the drawing block, and a bill that emptied without the row moving

[#612](https://github.com/aseeber/PyFiji/issues/612). `Image > Color > Display LUTs` runs,
and `ij.macro.Interpreter` leaves `command_survey.MECHANISM_NAMES` with four fifths of the
interpreter still unbuilt.

## 29. The bill went to zero and the row did not move

Four tickets priced this row as a bill of built-ins. #586 derived fifteen, #596 re-derived
twelve after paying three of them from another macro, #604 confirmed twelve, and this slice
paid all twelve: `getList`, `selectWindow`, `setForegroundColor`, `setBackgroundColor`,
`setColor`, `makeRectangle`, `drawString`, `setBatchMode`, `setJustification`, `setFont`,
`newImage` and `rename`. The count was **derived on every run** -- tokenize the jar's macro,
partition its function symbols against `functions.BUILT_IDS` -- so it could not have been
stale, and it was right every time.

`macros/ShowAllLuts.txt` then ran thirteen statements and stopped on its fourteenth:
`:16`'s `run("Select All")`, which is `ij.plugin.Selection("all")`. **A bill of built-ins
is a count of what a macro calls, and a macro also runs commands.** Nothing in this tree
derives the second list: `Executer` resolves a label through `Menus.getCommands()`, so the
edge from `SimpleCommands.java:44` to `Selection.java:29` is a string inside a resource and
not a call. `mechanism_reach.SITES` has the same blind spot from the other side and
[#555](https://github.com/aseeber/PyFiji/issues/555) recorded it on `Benchmark`.

The arm is three statements (`Selection.java:40-44`), so this slice built it:
`ij1/selection.py` is the chain with one argument answered and twenty refusing by name, and
it registers **one** of the class's twenty rows -- `Edit > Selection > Select All`, which is
also the second row this ticket moved.

## 30. `setFont`'s antialiasing flag is a Java precedence trap

`Functions.java:3192` is

    antialiasedText = IJ.isMacOSX()?true:false || size>=14;

and `||` binds tighter than `?:`, so it is `isMacOSX() ? true : (false || size>=14)`. On
macOS the size test is **dead**; on ADR 0001's Windows the whole expression is `size>=14`.
A reader who grouped it the other way gets the same answer on Windows and the opposite
reading of the author's intent. `macros/ShowAllLuts.txt:12` then passes `"antialiased"`,
which contains `"anti"` and so turns the flag back on at a size where `:3192` had cleared
it -- and the two words that would clear it again, `"non-"` and `"no-"`, are tested *after*,
so the chain's order decides and the string's does not.

## 31. The macro oracle is headless and the glyph atlas is not

`tools/macro_reference.js:51` sets `java.awt.headless=true` so that a macro error's modal
`GenericDialog` throws instead of appearing on somebody's desktop.
`tools/glyph_ink_reference.js` and `tools/glyph_pixels_reference.js` run with it **false**
(`glyph-ink-env.tsv:16`, `glyph-pixels-env.tsv:29`). Both decisions are right on their own
and **they do not compose**, because two ij1 subsystems read the display:

* `Menus.getImageJMenu` returns null with no display (`Menus.java:836-839`), so
  `IJ.getLuts()` answers an empty array and `getList("LUTs")` cannot be graded there.
* Java2D's **LCD text rasterizer reads the desktop's font-smoothing hints**. Measured:
  every `aa=true` row of `src/pyfiji/ij1/glyph_ink.txt` reproduces exactly under a headful
  `jjs` and **none** of them does under a headless one -- 100 to 190 of 224 code points per
  row, over all ten (style, size) pairs -- while every `aa=false` row agrees under both.

So the macro reference carries `builtin:drawstring_black` and `builtin:getlist_luts` as
**gated** cases, measured and not compared, and the drawing block is graded instead against
`docs/wayfinder/drawstring-reference.tsv`, which is the non-headless oracle:
`tests/test_macro_language.py` stages the same 180x60 processor, draws the same string
through the **macro** at the same place, and asserts the reference's own `px` digest for
all three justifications.

## 32. Two flags for one ij1 static, and the write went to the one nobody read

`Interpreter.batchMode` is a `public static boolean`. This port had it **twice**:
`ij1/macro.py`, where `ImagePlus.show` reads it, and `Interpreter.batchMode`, where
`Interpreter.run(String,String)` wrote it. The duplication arrived at
[#578](https://github.com/aseeber/PyFiji/issues/578) -- `macro.py`'s own comment said the
flag lives there *"because `macro.py` is the `ij.macro` package's only module"*, which
stopped being true on the commit that added `interpreter.py`.

Nothing could see it. Two modules were each correct in isolation, no instrument in this
tree looks for a field transcribed twice, and the only observable needed a built-in that
shows an image -- which is what this slice built. Unified, and the unification immediately
printed **two further defects the duplication had been hiding**:

* `ImagePlus.show:496`'s first disjunct, `IJ.isMacro() && ij==null`, had been declared
  unreachable on the ground that this port *"has no interpreter"*. It has had one since
  #578, so a headless macro's `newImage` raised where ij1 returns quietly.
* A headless `IJ.runMacroFile` leaves batch mode **on** -- ij1's own behaviour, since
  `finishUp:2069` only clears it for a macro that is not a called one -- so every test
  after `Invert LUTs` saw `ImagePlus.show` take the batch arm. `tests/conftest.py` grew
  `_no_leaked_batch_mode` for it.

## 33. `WindowManager.getImageCount` counts three things and this port counted one

`WindowManager.java:133-139` is `imageList.size() + Interpreter.getBatchModeImageCount()`,
and `1` if both are zero and there is a temp current image. `getImage:240` tests it before
the batch lookup at `:242`, so a port that read only the window list answers `None` for
every id `getIDList` just returned. That is what `selectWindow("ramp")` inside
`setBatchMode(true)` does, and `macro-reference.tsv`'s `builtin:selectwindow_batch` is what
caught it: ij1 answered with the 256x32 ramp and this port with the 256x48 sheet it had
never left.

## 34. An RGB pixel is a negative number

`ColorProcessor.getPixel(int,int)` returns the packed `int` **with its alpha byte**, and
`Functions.getPixel:983` widens that to a `double` -- so a white pixel is `0xFFFFFFFF` as a
signed Java int, **-1**. This port's plane is `uint32` and the read was 4294967295. Every
opaque RGB pixel was wrong by 2^32 and nothing could tell: `getPixel` is the only built-in
that reads one, and until `newImage` landed the macro language had no way to put an RGB
image in front of it.

## What is declared and not paid

* **`ij.plugin.Selection`'s other twenty arms**, named one by one in
  `selection.NOT_TRANSCRIBED` and sized there: four delegate to another `PlugIn`, nine want
  a `Roi` subclass or a mask, two are one statement, one is `ij.gui.RoiProperties` (a
  mechanism of its own) and four are geometry on the selection's points.
* **`Executer.loadLut`**, which is what the 36 `.lut` files in ADR 0001's install would
  need. `Display LUTs`' montage is 12 panels on this port's own menu bar and 48 on the
  measured one, so `command-effects.tsv:174`'s `img.w=1032` comes back and its `img.h=600`
  is `ceil(48/4)*50` where this bar gives 150.
* **`Functions.setColor(double)`** (`:794-875`), eighty lines of per-bit-depth range
  checking that end in `ImageProcessor.setValue`, which ADR 0007's frozen `Plane` has
  nowhere to latch. The three-argument arm is built.
* **`Colors.decode`** and ij1's colour-name table, so `setColor("#0000ff")` refuses and the
  thirteen names `Functions.getColor` knows do not. Those thirteen are **not**
  `Colors.getColor`'s eleven: `pink`, `darkgray` and `lightgray` are in one table and not
  the other.
* **`setFont("user")`**, which reads four `TextRoi` statics this port's sizing half does
  not carry; **`drawString`'s four-argument arm**, which fills `getStringBounds`' box with
  a background colour; **`makeRectangle`'s rounded form**; **`setBatchMode("hide")`**,
  which wants `ImagePlus.hide`; **`getList("java.properties")`** and
  **`getList("threshold.methods")`**, each of which is already a `MECHANISM_NAMES` entry.
* **`Functions.globalLineWidth`**, written only by the `setLineWidth` built-in, which is
  the one `PREDEFINED_FUNCTION` id this slice names and does not build --
  `getProcessor:927-928` reads it and ADR 0007 has no processor to set a line width on.
* **`Toolbar.setForegroundColor`'s tail below `:943`'s `instance==null` return** is built
  and unreachable without a widget: the `C123` icon loop, `ColorPicker.update`'s body,
  `setRoiColor` (which is `!IJ.isMacro()`-guarded and so unreachable from the one door this
  slice opened) and `fillColorSet`.
