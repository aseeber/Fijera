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
  `PREDEFINED_FUNCTION` or `STRING_FUNCTION` bands rather than more of the core.
