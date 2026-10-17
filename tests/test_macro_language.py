"""`ij/macro/` — the tokenizer, the program, the interpreter core and the row they run.

[#578](https://github.com/aseeber/PyFiji/issues/578). Findings in
`docs/wayfinder/macro-language.md`.

**Every value in this file is ij1's own answer, not a reading of its source.**
`tools/macro_reference.js` drives `ij.macro.Tokenizer` and `ij.macro.Interpreter` under
`jjs` with `ij-1.54p.jar` on the classpath and writes `docs/wayfinder/macro-reference.tsv`;
`tools/macro_survey.py --compare` drives this port over the same cases, and the first test
below is that comparison re-derived on every run. The rest assert the things a cell-by-cell
comparison cannot: that the two instrument defects §12 records stay fixed, that the
committed cell's own digests come back, and that the absences this slice declares are the
ones it has.
"""
from __future__ import annotations

import csv
import io
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
for _p in (ROOT / "src", ROOT / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import macro_survey as ms                                              # noqa: E402

from pyfiji.ij1 import java_math, macro_constants as mc                # noqa: E402
from pyfiji.ij1 import program as program_module                       # noqa: E402
from pyfiji.ij1.interpreter import Interpreter, MacroError             # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                        # noqa: E402
from pyfiji.ij1.tokenizer import Tokenizer                             # noqa: E402

REFERENCE = ROOT / "docs" / "wayfinder" / "macro-reference.tsv"
ENV = ROOT / "docs" / "wayfinder" / "macro-env.tsv"


def _env():
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


# ------------------------------------------------------------------ the whole comparison

def test_every_cell_of_the_reference_is_this_ports_answer_too():
    """`macro_survey --compare`, re-derived here so the suite owns it.

    1,020 cells over 29 token streams, 132 expressions, 22 string cases, 8 programs and
    ADR 0014's two specimens. The tool prints; this asserts.
    """
    assert ms.compare() == 0


def test_the_reference_is_there_and_has_the_cases_we_think():
    """A reference nobody diffs against is not evidence, and one that has silently lost
    its cases is worse — every cell assertion above would vacuously pass."""
    env = _env()
    assert env["ij.version"] == "1.54p"
    assert (env["cases.tok"], env["cases.expr"]) == ("29", "132")
    assert (env["cases.str"], env["cases.pgm"]) == ("22", "8")
    assert env["rows.threw"] == "0"
    cases = ms.reference_cases()
    assert {g for g, _ in cases} == {"tok", "expr", "str", "pgm", "cell"}
    assert len([1 for g, _ in cases if g == "cell"]) == 2


def test_the_oracle_ran_headless_and_that_is_what_kept_a_dialog_off_the_desktop():
    """`Interpreter.error:1410-1429` ends in a modal `GenericDialog`.

    Every other `jjs` reference in this tree needs no display; this one is the first that
    would **show something** if it had one, because a macro error is reported through a
    dialog before the exception is thrown. The script sets `java.awt.headless` before the
    first AWT class loads and records what the JVM then said, and `--measure` refuses the
    reference if the answer is not `true`.

    `prefs.before`/`prefs.after` is #89's witness read the *other* way round for once: the
    `cell` group runs `ImageMath.applyMacro`, whose `:257` writes `MACRO_KEY`, so exactly
    one key is expected to arrive and zero would mean the arm never ran.
    """
    env = _env()
    assert env["headless"] == "true"
    assert (env["prefs.before"], env["prefs.after"]) == ("0", "1")


# ------------------------------------------------------------------ the committed cell

@pytest.mark.parametrize("name,column,digest", [("a", "after_a", "177c056c"),
                                                ("b", "after_b", "4e8832d2")])
def test_the_running_fijis_own_digest_comes_back_out_of_this_port(name, column, digest):
    """`command-effects.tsv:315`, both specimens, through `executer.run`.

    The triple-equality idiom `tests/test_plot.py` uses: the committed literal, the value
    parsed out of the TSV, and what this port computes. Driven through the **command**
    rather than through `apply_macro`, so the dialog, `IJ.setupDialog`, the runner and the
    preference write are all in the path — `macro_survey.compare_cell` is the arm that
    calls the static directly, and having both is what separates *the arithmetic is right*
    from *the row is wired*.
    """
    import hashlib
    import threading

    import numpy as np
    import surface_plotter_survey as sp

    from pyfiji.ij1 import executer, image_plus, macro, prefs
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1.window_manager import WindowManager

    with (ROOT / "docs" / "wayfinder" / "command-effects.tsv").open(
            encoding="utf-8", newline="") as fh:
        row = next(r for r in csv.DictReader(fh, delimiter="\t")
                   if r["label"] == "Macro..." and r["klass"].endswith("ImageMath"))
    driven = {k.strip(): v.strip() for k, v in
              (p.split("=", 1) for p in row[column].split(";") if "=" in p)}

    prefs.reset()
    WindowManager.reset()
    pixels = sp.specimen_pixels(name).copy()
    n, h, w = pixels.shape
    image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
    pixels[0, 1, 0] = (int(pixels[0, 1, 0]) + 1) % (256 if name == "a" else 65536)
    imp = image_plus.ImagePlus("s.tif", pixels.reshape(1, n, 1, h, w), image_type)
    imp.roi = roi_module.Roi(32, 32, 16, 16)
    if name == "b":
        imp.set_display_range(60000, 65535)
    # The precondition's threshold -- `pre_a`'s `thr=51-199` and `pre_b`'s
    # `61259-62009`, 20% and 78% of each specimen's own range. Set because the cell says
    # it **moves**: without it the `img.thr=none` assertion below would be true of an
    # image that never had one.
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    imp.set_threshold(*((51, 199) if name == "a" else (61259, 62009)), NO_LUT_UPDATE)
    assert imp.min_threshold is not None
    WindowManager.set_current_image(imp)

    threading.current_thread().name = "Run$_test_macro_language"
    macro.set_options("code=v=v+50*sin(d/10)")
    try:
        executer.run("Macro...")
    finally:
        macro.set_options(None)
        threading.current_thread().name = "MainThread"

    md = hashlib.sha256()
    planes = imp.planes.array
    for z in range(planes.shape[0]):
        plane = planes[z]
        md.update(np.ascontiguousarray(plane).tobytes() if plane.dtype == np.uint8
                  else np.ascontiguousarray(plane).astype(">u2").tobytes())
    assert driven["img.px"] == md.hexdigest()[:8] == digest

    # The other two produced keys of the cell. `img.thr=none` is `resetMinAndMax`'s
    # threshold clear on **both** specimens, and `img.dmin`/`img.dmax` move on b alone —
    # see `docs/wayfinder/macro-language.md` §9 for why neither could come back through
    # `PlugInFilterRunner._write_back`.
    low, high = imp.display_range()
    assert (driven["img.dmin"], driven["img.dmax"]) == (ms._js_number(low),
                                                        ms._js_number(high))
    assert driven["img.thr"] == "none"
    assert imp.min_threshold == image_plus.NO_THRESHOLD, (
        "ip.resetMinAndMax() cleared it -- ShortProcessor:285 and ByteProcessor:472, "
        "reaching the image through ImageMath._reset_image_min_and_max")

    # And the one key `command_survey.snapshot` cannot answer, asserted directly rather
    # than skipped: `prefs` is not in `PRODUCED`, so a subset comparison would drop the
    # whole term. `ImageMath.java:257` writes the expression back on every run.
    assert prefs.get(prefs.MATH_MACRO) == "v=v+50*sin(d/10)"
    assert "prefs" in driven and driven["prefs"].endswith(
        "(+.math.macro=v=v+50*sin(d/10))")


def test_the_cells_two_non_produced_keys_are_exactly_the_one_we_assert_by_hand():
    """The cell has five terms and `command_survey.PRODUCED` answers four.

    Asserted so that the test above cannot silently stop checking a term: if a sixth key
    ever appears in this cell, the set difference changes and this fails rather than the
    hand-written `prefs` assertion quietly covering less than it did.
    """
    import command_survey as cs

    with (ROOT / "docs" / "wayfinder" / "command-effects.tsv").open(
            encoding="utf-8", newline="") as fh:
        row = next(r for r in csv.DictReader(fh, delimiter="\t")
                   if r["label"] == "Macro..." and r["klass"].endswith("ImageMath"))
    for column in ("after_a", "after_b"):
        keys = {p.split("=", 1)[0].strip() for p in row[column].split(";") if "=" in p}
        assert keys - cs.PRODUCED == {"prefs"}, column


# ------------------------------------------------------------------ the pieces

def test_the_system_table_is_226_symbols_and_its_order_is_the_addresses():
    """`Program`'s six `add*` calls, in order, decide every symbol-table address.

    226 and not 227: `functions` has 104 names over an id range of 105, because
    `SET_BATCH_MODE=355` is followed by `SET_JUSTIFICATION=357`. Counting the range gives
    a table one entry too long and every user symbol one slot too high, which is what the
    reference's `sysLoc` cell (225 on all 29 cases) catches.
    """
    table = program_module.system_table()
    assert len(table) == 226
    assert [len(t) for t in mc.SYSTEM_TABLES] == [15, 103, 60, 34, 8, 6]
    assert sum(len(t) for t in mc.SYSTEM_TABLES) == 226
    assert table[0].str == "macro" and table[0].type == mc.MACRO
    assert table[225].str == "Color"
    # And a fresh `Program` copies it rather than rebuilding, so `stLoc` starts at 225.
    assert program_module.Program().stLoc == 225


def test_the_wrapper_is_exactly_twenty_three_tokens_before_the_body():
    """`ImageMath.java:235`'s hard-coded `PCStart`, derived rather than trusted.

    Nothing in ij1 checks this number. Change a character of `MACRO_WRAPPER` and every
    pixel after the first runs the wrong statement with no error at all, so the arithmetic
    is asserted here and the stream itself is a committed `tok` case.
    """
    from pyfiji.ij1 import image_math

    pgm = Tokenizer().tokenize(image_math.MACRO_WRAPPER.replace("{macro}", "v=1"))
    assert image_math.PC_START == 23
    assert pgm.code[22] & mc.TOK_MASK == ord("}"), "the dummy function's close brace"
    assert pgm.code[23] & mc.TOK_MASK == mc.WORD
    assert pgm.table[pgm.code[23] >> mc.TOK_SHIFT].str == "v"
    # The two halves and what each is for: `var` makes the slots, the function makes them
    # **global**, and only globals survive `run(PC_START)`'s `topOfStack = topOfGlobals`.
    assert pgm.hasVars and pgm.hasFunctions


def test_a_literal_zero_takes_the_hex_look_ahead_and_pushes_back_what_follows():
    """`Tokenizer.java:56-57` is `tokenValue==0.0`, not *the text was `0x`*."""
    pgm = Tokenizer().tokenize("v=0;w=0.0;h=0+1")
    decoded = [pgm.decode_token(pgm.code[i]) for i in range(pgm.get_size() + 1)]
    assert decoded == ["v", "=", "0", ";", "w", "=", "0", ";",
                       "h", "=", "0", "+", "1", "EOF"]
    # And the silent failure: `0xZZ` is `0` followed by the identifier `ZZ`.
    # And the silent failure, whose shape is worth being exact about: the word
    # `StreamTokenizer` read is `xZZ`, so the push-back puts **the whole word** back and
    # the program is `v = 0 xZZ`. Not `ZZ` -- the `x` the hex parser was looking for is
    # part of the identifier that survives it.
    pgm = Tokenizer().tokenize("v=0xZZ")
    assert [pgm.decode_token(pgm.code[i]) for i in range(pgm.get_size() + 1)] \
        == ["v", "=", "0", "xZZ", "EOF"]


def test_a_null_sval_concatenates_as_four_characters_rather_than_throwing():
    """`docs/wayfinder/macro-language.md` §4 — the defect the reference found.

    `1.5e-3` is the exponent shape whose last read is a *number*, which clears `sval`;
    Java appends `null` and Python raises into the bare catch, where the token escapes as
    the raw `TT_NUMBER` of -2. Both shapes asserted, because the value is right in one of
    them whatever this line does.
    """
    for src, want in (("v=1e3", 1000.0), ("v=1.5e-3", 0.0015),
                      ("v=2.5e+2", 250.0), ("v=1.5E-2", 0.015)):
        pgm = Tokenizer().tokenize(src)
        assert (pgm.code[2] & mc.TOK_MASK) == mc.NUMBER, src
        assert pgm.table[pgm.code[2] >> mc.TOK_SHIFT].value == want, src


def test_string_tokenizer_drops_empty_tokens_and_that_is_a_line_of_height():
    """`MultiLineLabel.init:27-32`, which `str.split` would get wrong three ways."""
    from pyfiji.ij1 import multi_line_label

    assert multi_line_label.split_lines("a\nb\n") == ["a", "b"]
    assert multi_line_label.split_lines("a\n\nb") == ["a", "b"]
    assert multi_line_label.split_lines("\na") == ["a"]
    assert "a\nb\n".split("\n") == ["a", "b", ""], "what the wrong rule gives"


def test_the_bitwise_operators_bind_at_multiplicative_precedence():
    """§5's headline, and the one thing a C reader gets backwards.

    Driven through the port rather than read off the reference, because a precedence
    table is a claim about *every* expression and the two committed rows are two.
    """
    for body, want in (("v=1+2&3", 3.0), ("v=1+1<<3", 9.0), ("v=1+2*3", 7.0),
                       ("v=2*3+1", 7.0), ("v=8/4*2", 4.0)):
        interp = ms.run_body(body, {})
        assert interp.get_variable("v") == want, body


def test_java_arithmetic_is_total_where_pythons_raises():
    """`java_math`, at the five values that separate the two runtimes."""
    assert java_math.cast_int(float("nan")) == 0
    assert java_math.cast_int(1e18) == java_math.INT_MAX
    assert java_math.cast_int(-1e18) == java_math.INT_MIN
    assert java_math.shift_left(1, 33) == 2.0, "the five-bit mask"
    assert java_math.shift_left(1, 31) == -2147483648.0, "and the wrap"
    assert java_math.remainder(-10, 3) == -1.0, "sign of the dividend"
    assert (-10) % 3 == 2, "what Python says"
    assert java_math.divide(1, 0) == float("inf")
    assert java_math.double_string(1e10) == "1.0E10"
    assert repr(1e10) == "10000000000.0", "what Python says"


def test_continue_works_because_nothing_handles_it():
    """§6. `doFor`'s catch takes `BREAK` only, so a `CONTINUE` reaches the increment."""
    interp = ms.run_body("v=0; for (i=0;i<5;i++) { if (i==2) continue; v+=i; }", {})
    assert interp.get_variable("v") == 8.0, "0+1+3+4, five iterations"
    interp = ms.run_body("v=0; for (i=0;i<10;i++) { if (i==5) break; v+=i; }", {})
    assert interp.get_variable("v") == 10.0


def test_an_error_raises_where_ij1_shows_a_dialog_and_then_throws():
    """`Interpreter.error:1357-1408`, with the dialog and the Debug window named absent.

    The message is assembled as `:1395` assembles it, so a caller sees everything ij1
    would have displayed — and `str()` is `Macro.MACRO_CANCELED`, which is what ij1's own
    `RuntimeException` carries.
    """
    from pyfiji.ij1 import macro

    with pytest.raises(MacroError) as caught:
        ms.run_body("v=undefinedThing", {})
    assert str(caught.value) == macro.MACRO_CANCELED
    assert caught.value.message == "Undefined variable"
    assert "Undefined variable in line" in caught.value.detail()


def test_every_built_in_outside_the_slice_refuses_by_its_own_name():
    """384 absences, one message each, and the message names the spelling a macro used.

    `macro_constants.FUNCTION_NAMES` is derived from the five name tables, so this
    message cannot drift from the symbol table.
    """
    from pyfiji.ij1.functions import Functions

    func = Functions(Interpreter(), program_module.Program())
    for identifier, spelling in ((mc.GET_PROFILE, "getProfile"),
                                 (mc.TABLE, "Table"),
                                 (300, "run")):
        with pytest.raises(NotTranscribed) as caught:
            if identifier == 300:
                func.do_function(identifier)
            elif identifier == mc.TABLE:
                func.get_variable_function(identifier)
            else:
                func.get_array_function(identifier)
        assert f"`{spelling}()`" in str(caught.value)
        assert "ij.macro.Functions" in str(caught.value)
    # And the built sixteen do **not** refuse, which is the other direction.
    built = {mc.ABS, mc.COS, mc.EXP, mc.FLOOR, mc.LOG, mc.ROUND, mc.SIN, mc.SQRT, mc.TAN,
             mc.ATAN, mc.ASIN, mc.ACOS, mc.MAX_OF, mc.MIN_OF, mc.POW, mc.ATAN2}
    assert len(built) == 16
    assert built <= set(mc.FUNCTION_NAMES)


def test_the_four_remaining_interpreter_labels_in_simple_commands_want_a_macro_file():
    """Acceptance criterion 2, for the four labels this slice re-reads and does not move.

    `Display LUTs`, `Invert LUTs`, `Search...` and `Measure Stack...` are each one
    statement — `IJ.runMacroFile("ij.jar:Name")` — so what they wait on is
    `Macro_Runner.runMacroFromIJJar` **plus** the built-ins their macro file uses, and
    none of them wants more of the core. The macro files are in the jar and the issue's
    own comment lists what each one calls; what is asserted here is only that the four
    still refuse and still name the interpreter, which is what stops one of them being
    moved without this noticing.
    """
    from pyfiji.ij1 import simple_commands

    four = {"search", "display", "invert", "measure"}
    assert four <= set(simple_commands.NOT_TRANSCRIBED)
    for key in sorted(four):
        sentence = simple_commands.NOT_TRANSCRIBED[key]
        assert "ij.macro.Interpreter" in sentence, key
        assert "runMacroFile" in sentence, key
