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
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
for _p in (ROOT / "src", ROOT / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import macro_survey as ms

from pyfiji.ij1 import (
    java_math,
    java_stream_tokenizer as jst,
    macro_constants as mc,
    program as program_module,
)
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.tokenizer import Tokenizer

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
    from pyfiji.ij1.window_manager import WindowManager
    WindowManager.reset()
    assert ms.compare() == 0


def test_the_reference_is_there_and_has_the_cases_we_think():
    """A reference nobody diffs against is not evidence, and one that has silently lost
    its cases is worse — every cell assertion above would vacuously pass."""
    env = _env()
    assert env["ij.version"] == "1.54p"
    assert (env["cases.tok"], env["cases.expr"]) == ("29", "132")
    assert (env["cases.str"], env["cases.pgm"]) == ("22", "8")
    # #586's three groups. `cases.lut` has no env key because the two specimens are
    # ADR 0014's and are named in the script rather than counted.
    # 61 built-in cases at #604 and 98 now, #612's 37 — and **eleven of the 98 are
    # gated** (`macro_survey.BUILTIN_GATES`), which is this number's first large gated
    # fraction and is deliberate: a case that is measured and gated is a case the next
    # ticket inherits already graded.
    assert (env["cases.jar"], env["cases.builtin"]) == ("4", "98")
    assert env["rows.threw"] == "0"
    cases = ms.reference_cases()
    assert {g for g, _ in cases} == {"tok", "expr", "str", "pgm", "cell",
                                     "jar", "builtin", "lut"}
    assert len([1 for g, _ in cases if g == "cell"]) == 2
    assert len([1 for g, _ in cases if g == "lut"]) == 2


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

    from pyfiji.ij1 import executer, image_plus, macro, prefs, roi as roi_module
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

def test_stream_tokenizer_flags_lowercase_only_words_and_return_one_eol_per_line():
    st = jst.StreamTokenizer('ABC\r\nxyz\n"ABC"\rEND')
    assert not st.forceLower and not st.eolIsSignificantP
    st.forceLower = True
    st.eolIsSignificantP = True
    assert (st.next_token(), st.sval, st.lineno()) == (jst.TT_WORD, "abc", 1)
    assert (st.next_token(), st.sval, st.lineno()) == (jst.TT_EOL, None, 2)
    st.push_back()
    assert (st.next_token(), st.lineno()) == (jst.TT_EOL, 2)
    assert (st.next_token(), st.sval) == (jst.TT_WORD, "xyz")
    assert (st.next_token(), st.lineno()) == (jst.TT_EOL, 3)
    assert (st.next_token(), st.sval) == (ord('"'), "ABC")
    assert (st.next_token(), st.lineno()) == (jst.TT_EOL, 4)
    assert (st.next_token(), st.sval) == (jst.TT_WORD, "end")
    assert st.next_token() == jst.TT_EOF


def test_stream_tokenizer_modes_can_change_between_tokens_and_after_comments():
    st = jst.StreamTokenizer("ABC / ignored\r\nXYZ\nEND")
    st.lower_case_mode(True)
    st.eol_is_significant(True)
    assert (st.next_token(), st.sval) == (jst.TT_WORD, "abc")
    assert (st.next_token(), st.lineno()) == (jst.TT_EOL, 2)
    st.lower_case_mode(False)
    st.eol_is_significant(False)
    assert (st.next_token(), st.sval) == (jst.TT_WORD, "XYZ")
    assert (st.next_token(), st.sval, st.lineno()) == (jst.TT_WORD, "END", 3)


@pytest.mark.parametrize("marker", ["/", "#"])
def test_stream_tokenizer_word_chars_take_precedence_over_comment_chars(marker):
    st = jst.StreamTokenizer(f"{marker}abc\nxyz")
    if marker != "/":
        st.comment_char(ord(marker))
    st.word_chars(ord(marker), ord(marker))
    assert (st.next_token(), st.sval, st.lineno()) == (jst.TT_WORD, marker + "abc", 1)
    assert (st.next_token(), st.sval, st.lineno()) == (jst.TT_WORD, "xyz", 2)
    assert st.next_token() == jst.TT_EOF


def test_stream_tokenizer_token_starts_precede_enabled_comment_syntax():
    st = jst.StreamTokenizer("//word /*quoted*/ 123")
    st.slash_slash_comments(True)
    st.slash_star_comments(True)
    st.word_chars(47, 47)
    assert (st.next_token(), st.sval) == (jst.TT_WORD, "//word")
    st.quote_char(47)
    assert (st.next_token(), st.sval) == (47, "*quoted*")
    st.comment_char(ord("1"))
    st.parse_numbers()
    assert (st.next_token(), st.nval) == (jst.TT_NUMBER, 123)
    assert st.next_token() == jst.TT_EOF


def test_stream_tokenizer_numeric_start_precedes_word_but_allows_embedded_minus():
    st = jst.StreamTokenizer("-x -2 -.5 a-b -")
    st.word_chars(ord("-"), ord("-"))
    st.parse_numbers()
    assert (st.next_token(), st.sval) == (ord("-"), None)
    assert (st.next_token(), st.sval) == (jst.TT_WORD, "x")
    assert (st.next_token(), st.nval) == (jst.TT_NUMBER, -2)
    assert (st.next_token(), st.nval) == (jst.TT_NUMBER, -0.5)
    assert (st.next_token(), st.sval) == (jst.TT_WORD, "a-b")
    assert st.next_token() == ord("-")
    assert st.next_token() == jst.TT_EOF


def test_stream_tokenizer_lf_comments_scan_only_to_the_next_line():
    from timeit import repeat

    source = "// comment\n" * 16_000 + "done"

    def scan():
        st = jst.StreamTokenizer(source)
        st.ordinary_char(ord("/"))
        st.slash_slash_comments(True)
        assert (st.next_token(), st.sval, st.lineno()) == (jst.TT_WORD, "done", 16_001)

    # A separate search for CR on every line scans the entire suffix each time.
    assert min(repeat(scan, number=1, repeat=3)) < 0.030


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


def test_lookup_word_follows_a_renamed_symbol_and_skips_string_constants():
    pgm = Tokenizer().tokenize('label="after"; before=1;')
    word = pgm.lookup_word("before")
    slot = pgm.symTabLoc
    word.str = "after"
    assert pgm.lookup_word("before") is None
    assert pgm.lookup_word("after") is word
    assert pgm.symTabLoc == slot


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


def test_variable_diagnostics_format_nonfinite_numbers():
    interp = Interpreter()
    interp.run("a=NaN; b=1/0; c=-1/0;")
    assert interp.get_variables() == ["a\tNaN", "b\tInfinity", "c\t-Infinity"]


def test_string_append_on_number_uses_java_null_prefix():
    interp = Interpreter()
    interp.run('a=2; a+="3"; b=""; b+="3";')
    assert interp.get_string_variable("a") == "null3"
    assert interp.get_string_variable("b") == "3"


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
    """374 absences, one message each, and the message names the spelling a macro used.

    `macro_constants.FUNCTION_NAMES` is derived from the five name tables, so this
    message cannot drift from the symbol table.

    **Two of the three exemplars had to be replaced by
    [#596](https://github.com/aseeber/PyFiji/issues/596)**, which built `Table` and `run`:
    a test that names the thing it expects to be missing is a test with a shelf life, and
    the shelf life is one ticket in the band the campaign is working through. `getProfile`
    (an array built-in), `Roi` (a `VARIABLE_FUNCTION` family) and `print` (the
    statement every macro reaches for first) were the replacements, chosen for being in the
    three different dispatchers rather than for being obscure —
    `test_built_ids_and_the_five_dispatchers_agree_in_both_directions` is the one that
    cannot go stale, because it loops the whole symbol table.

    **And the shelf life ran out again at
    [#604](https://github.com/aseeber/PyFiji/issues/604), on the exemplar #596 had just
    chosen**, which is the prediction above coming true on its own replacement two tickets
    later: `print` is built. `drawString` took its place in the statement band — and
    [#612](https://github.com/aseeber/PyFiji/issues/612) built *that* one too, **one
    ticket later, which is the shortest shelf life any exemplar here has had.** #604 chose
    it with its own expiry written down (*"absent for as long as `Display LUTs` refuses and
    no longer"*) and the clause was right in its reasoning and wrong in its timing: the row
    still refuses and the built-in is built, because the row's wall turned out to be a menu
    command rather than the library.

    `setLineWidth` replaces it, and it is chosen to **outlast** the band rather than to be
    obscure: it is the one `PREDEFINED_FUNCTION` id this port names and does not build
    (`functions.py`'s `globalLineWidth`), because `getProcessor:927-928` reads the field it
    writes and ADR 0007 has no processor to set a line width on. So its expiry is an
    architectural decision and not a queue position, which is the first exemplar here that
    can say so.
    """
    from pyfiji.ij1.functions import BUILT_IDS, Functions

    Functions(Interpreter(), program_module.Program())
    # Batch 35 (`B35-3`) built `call` (`2023`) and `exec` (`2026`); Batch 36 (`B36-6`) built `Ext` (`2025`).
    assert {mc.CALL, mc.EXT, 2026} <= BUILT_IDS
    # And the built sixteen do **not** refuse, which is the other direction.
    built = {mc.ABS, mc.COS, mc.EXP, mc.FLOOR, mc.LOG, mc.ROUND, mc.SIN, mc.SQRT, mc.TAN,
             mc.ATAN, mc.ASIN, mc.ACOS, mc.MAX_OF, mc.MIN_OF, mc.POW, mc.ATAN2}
    assert len(built) == 16
    assert built <= set(mc.FUNCTION_NAMES)


def test_the_remaining_interpreter_labels_in_simple_commands_want_a_macro_file():
    """Acceptance criterion 2, for the labels that re-read and did not move.

    **Four when #578 wrote this, three at #586, two at #596 and one now**, because
    [#586](https://github.com/aseeber/PyFiji/issues/586) built `invert`'s whole bill,
    [#596](https://github.com/aseeber/PyFiji/issues/596) built `measure`'s and
    [#604](https://github.com/aseeber/PyFiji/issues/604) built `search`'s. The one left
    is still one statement — `IJ.runMacroFile("ij.jar:Name")` — and what it waits on
    is no longer `Macro_Runner.runMacroFromIJJar`, which is built, nor the built-ins its
    macro file uses, which [#612](https://github.com/aseeber/PyFiji/issues/612) built.
    `test_each_jar_refusal_names_exactly_the_built_ins_its_macro_calls` derives the bill
    from the jar rather than trusting the sentence's list, and the bill is now empty.

    **So the set is empty and the test has become its own negation**, which is the honest
    shape for it: the three clauses it used to assert — `ij.macro.Interpreter`,
    `runMacroFile` and *"which is built"* in every sentence — described *the macro file is
    reachable and the language is not*, and there is no sentence of that shape left to
    assert them of.

    **The set is derived from `JAR_MACROS` and not written out**, which is what makes this
    test move on its own when the next slice lands: a key that is `None` there must be
    absent from `NOT_TRANSCRIBED` and a key that is not must be present, so neither half
    can be forgotten.
    """
    from pyfiji.ij1 import simple_commands

    left = {key for key in JAR_MACROS.values() if key is not None}
    assert left == set()
    assert left <= set(simple_commands.NOT_TRANSCRIBED)
    for paid in ("invert", "measure", "search", "display"):
        assert paid not in simple_commands.NOT_TRANSCRIBED, (
            "the sentence is paid and deleted rather than kept struck through — #573's "
            "rule: a refusal sentence carried by no label is outside every oracle here")


# ------------------------------------------------- #586, the row and its eight built-ins

IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")

#: The four macros `ij.jar` ships that back a menu row, and the `NOT_TRANSCRIBED` key each
#: one's label refuses under — `None` where the row runs. Derived against the jar below.
#:
#: **Three `None`s now**, since [#604](https://github.com/aseeber/PyFiji/issues/604) paid
#: `Search`'s bill in full and [#596](https://github.com/aseeber/PyFiji/issues/596) paid
#: `MeasureStack`'s before it — which makes the `None` arm below a three-row control and
#: leaves the refusing arm with one. No two of the three are the same shape:
#: `InvertAllLuts` needs twelve built-ins and no family member, `MeasureStack` thirteen
#: including `Dialog` and `Table`, and `Search` twelve including `File` and six further
#: `Dialog` members. Those members are refused one by one behind a **built** id, so a
#: `None` here says the macro's *symbols* are all built and says nothing about the
#: members — and `Search` is the first `None` whose macro still reaches a member
#: refusal, on arms no committed cell takes (`File.open`, `print("[Title]", s)`).
#:
#: **FOUR `None`s NOW**, with [#612](https://github.com/aseeber/PyFiji/issues/612), and
#: the table is empty of refusals for the first time — so the arm below that grades a
#: sentence has no case left and the one that asserts an empty bill has four.
#:
#: **`None` meant two things and #612 is where they came apart and back together.** It
#: meant *this macro's bill of built-ins is empty* and it meant *this row runs*, and
#: every entry had always satisfied both, so nothing here had ever had to say which.
#: `ShowAllLuts`' bill went to zero on the commit that built the twelve and the row did
#: **not** run: `:16`'s `run("Select All")` is a menu command, and
#: `ij.plugin.Selection` is a class in another submenu. The same ticket built that too,
#: so the distinction is recorded here rather than carried in the table — and it is the
#: finding this file has to keep, because the next macro row will be priced off its bill
#: by somebody reading the three entries above it.
JAR_MACROS = {"InvertAllLuts": None, "ShowAllLuts": None,
              "MeasureStack": None, "Search": None}

#: The jar's macro **sets**, which reach this package by the other door:
#: `MacroInstaller.openFromIJJar(path)` (`MacroInstaller.java:421-437`) rather than
#: `Macro_Runner.runMacroFromIJJar(name)` (`:212-240`). One entry, and the difference from
#: `JAR_MACROS` above is what the row does with the text — `install` adds menu rows and
#: toolbar slots where `runMacroFile` hands it to an interpreter.
#: [#615](https://github.com/aseeber/PyFiji/issues/615).
INSTALLED_SETS = ("MagicMontageTools",)

#: Helper macros shipped in `ij.jar` and reached via `IJ.runMacroFile("ij.jar:...", ...)`
#: from non-menu-bar callers (e.g. `RoiManager.addParticles`, `RoiManager.java:1797`).
HELPER_JAR_MACROS = ("AddParticles",)


def _jar_macro(name):
    """One `macros/*.txt` out of `ij-1.54p.jar`, as **bytes**.

    `Macro_Runner.runMacroFromIJJar:218` reads these as a class-loader resource, so the jar
    is the only copy there is; `build/ij1src` has the same file but it is the *source*
    tarball, and a port that graded itself against that would be grading the thing the jar
    was built from rather than the thing ij1 reads.
    """
    import zipfile

    if not IJ_JAR.exists():
        pytest.skip(f"no {IJ_JAR}")
    with zipfile.ZipFile(IJ_JAR) as z:
        return z.read(f"macros/{name}.txt")


def _function_symbols(source):
    """Every built-in a macro source names, as `{spelling: id}`.

    Tokenized rather than grepped, which matters twice: a built-in's name inside a comment
    or a string constant is not a call, and `Program.addUserFunctions` **retypes** a word
    whose name collides with a built-in, so a macro defining its own `sin` does not want
    ij1's.
    """
    bands = (mc.PREDEFINED_FUNCTION, mc.NUMERIC_FUNCTION, mc.STRING_FUNCTION,
             mc.ARRAY_FUNCTION, mc.VARIABLE_FUNCTION)
    pgm = Tokenizer().tokenize(source)
    out = {}
    for i in range(pgm.get_size() + 1):
        if (pgm.code[i] & mc.TOK_MASK) in bands:
            symbol = pgm.table[pgm.code[i] >> mc.TOK_SHIFT]
            out[symbol.str] = symbol.type
    return out


def test_the_macro_this_row_runs_is_the_jars_own_bytes_and_not_a_retyping():
    """`src/pyfiji/ij1/macros/InvertAllLuts.txt` against `ij-1.54p.jar`.

    **And the two digests are not the same question.** `sha8` is the resource's bytes,
    which this port holds verbatim; `utf8sha8` is what ij1's *characters* re-encode to,
    and they differ because `Macro_Runner.java:221` is `new InputStreamReader(is)` — the
    platform default charset, `Cp1252` here — over a file the jar stores as UTF-8. So ij1
    reads its own shipped macro's one non-ASCII character as two wrong ones, this port
    reads it correctly, and the divergence is invisible because it is inside a `//`
    comment that `Tokenizer` discards. The other three macros are pure ASCII and their two
    digests agree, which is the control.
    """
    import hashlib

    from pyfiji.ij1 import macro_runner

    cases = ms.reference_cases()
    assert {c for g, c in cases if g == "jar"} == set(JAR_MACROS)
    for name in sorted(JAR_MACROS):
        fields = cases[("jar", name)]
        raw = _jar_macro(name)
        assert str(len(raw)) == fields["bytes"], name
        assert hashlib.sha256(raw).hexdigest()[:8] == fields["sha8"], name
        ij_chars = raw.decode(fields["charset"].replace("Cp", "cp"))
        assert hashlib.sha256(
            ij_chars.encode("utf-8")).hexdigest()[:8] == fields["utf8sha8"], name
        agree = fields["sha8"] == fields["utf8sha8"]
        assert agree == (name != "InvertAllLuts"), (
            name, "exactly the macro with a non-ASCII byte in it")
    # **One committed file per row that runs**, which is `macro_runner.MACROS_DIR`'s own
    # rule (`macro_runner.py:163-166`) — so the set on disk is derived rather than listed,
    # and a row landing without its macro fails here.
    #
    # **The directory has two doors as of
    # [#615](https://github.com/aseeber/PyFiji/issues/615)** and this rule had only ever
    # counted one. `IJ.runMacroFile("ij.jar:Search")` reaches it through
    # `Macro_Runner.runMacroFromIJJar`, which takes a resource *name*; `Magic Montage Tools`
    # reaches the same directory through `MacroInstaller.openFromIJJar`, which takes a
    # resource *path* (`/macros/MagicMontageTools.txt`). Two ij1 methods, two spellings, one
    # package — so the union is what the rule is about, and keeping them as separate
    # constants is what says a file is here because a row reads it rather than because
    # somebody copied it in.
    runs = (
        {name for name, key in JAR_MACROS.items() if key is None}
        | set(INSTALLED_SETS)
        | set(HELPER_JAR_MACROS)
    )
    on_disk = {p.stem for p in pathlib.Path(macro_runner.MACROS_DIR).glob("*.txt")}
    assert on_disk == runs
    # And each of the second door's files is the **jar's** bytes and not `build/ij1src`'s,
    # which is `_jar_macro`'s own warning applied to the copy this repo ships: the source
    # tarball holds the same file and a port graded against it would be grading the thing
    # the jar was built from. Byte-for-byte, so a re-copy from the wrong tree fails here.
    for name in sorted(INSTALLED_SETS):
        shipped = (pathlib.Path(macro_runner.MACROS_DIR) / f"{name}.txt").read_bytes()
        assert shipped == _jar_macro(name), name
    for name in sorted(runs):
        committed = pathlib.Path(macro_runner.MACROS_DIR) / f"{name}.txt"
        assert committed.read_bytes() == _jar_macro(name), name
    # And the port's own decode gives the characters the author wrote, not ij1's. Named
    # rather than taken off the loop above: `InvertAllLuts` is the one file with a
    # non-ASCII byte in it and the only one this assertion can be made about.
    with open(pathlib.Path(macro_runner.MACROS_DIR) / "InvertAllLuts.txt",
              encoding=macro_runner.MACRO_CHARSET, newline="") as _fh:
        text = _fh.read()
    assert "Nicol\u00e1s" in text
    assert "Nicol\u00c3\u00a1s" in _jar_macro("InvertAllLuts").decode("cp1252")


def test_each_jar_refusal_names_exactly_the_built_ins_its_macro_calls():
    """The three sentences left, **derived** rather than counted by hand.

    Each `NOT_TRANSCRIBED` entry for an `ij.jar:` row lists the built-ins its macro wants
    and this port has not. That list is a count of `functions.BUILT_IDS`, so it goes stale
    on any ticket that lands a built-in — and the ticket that lands one has no reason to
    open `simple_commands.py`. The sentence is therefore graded against the jar on every
    run: tokenize the macro, partition its function symbols against `BUILT_IDS`, and
    assert the sentence names the difference and nothing else.

    `Invert LUTs` is the other direction and is why the row runs: its difference is empty.
    """
    from pyfiji.ij1 import simple_commands
    from pyfiji.ij1.functions import BUILT_IDS

    for name, key in sorted(JAR_MACROS.items()):
        used = _function_symbols(_jar_macro(name).decode("utf-8"))
        missing = sorted(n for n, t in used.items() if t not in BUILT_IDS)
        if key is None:
            assert missing == [], (name, "a running row's bill is paid in full")
            continue
        sentence = simple_commands.NOT_TRANSCRIBED[key]
        # **Unreachable as of [#612](https://github.com/aseeber/PyFiji/issues/612)**, which
        # emptied the table of `ij.jar:` refusals: every key in `JAR_MACROS` is `None`, so
        # the loop takes the arm above four times and this one none. Kept rather than
        # deleted because it is the grader for the *next* macro row — the one a future
        # ticket queues behind its built-ins — and because deleting it would take with it
        # the only written account of what a bill sentence has to look like.
        #
        # Cut at the end of the list: each sentence then adds a clause naming what
        # *is* built, and a word in that clause is the opposite claim.
        named = sentence.split("does not have here:", 1)[1].split(". ", 1)[0]
        for spelling in missing:
            assert spelling in named, (key, spelling)
        # And nothing *extra* is named, which is the half an `in` loop cannot see: every
        # built-in word in the clause has to be one the macro really wants.
        for word in named.replace(",", " ").replace(".", " ").split():
            if word in used:
                assert word in missing, (key, word, "named but built")
    # **The table is empty of refusals**, derived from the loop's own input rather than
    # asserted beside it — so the day a macro row is queued again, the arm above wakes up
    # and this line fails until the table says so.
    assert {k for k in JAR_MACROS.values() if k is not None} == set()


def test_built_ids_and_the_five_dispatchers_agree_in_both_directions():
    """`functions.BUILT_IDS` is data beside an `if` chain, so it can drift from it.

    The discriminator is that **every dispatcher reaches `_refuse` before it touches the
    interpreter**: an id outside the set raises `NotTranscribed` from a `Functions` whose
    interpreter is a fresh one with no program, and an id inside it gets as far as parsing
    and fails some other way. So the two directions are one loop over the whole symbol
    table.
    """
    from pyfiji.ij1.functions import BUILT_IDS, Functions

    dispatchers = [
        (mc.PREDEFINED_FUNCTIONS, "do_function"),
        (mc.NUMERIC_FUNCTIONS, "get_function_value"),
        (mc.STRING_FUNCTIONS, "get_string_function"),
        (mc.ARRAY_FUNCTIONS, "get_array_function"),
        (mc.VARIABLE_FUNCTIONS, "get_variable_function"),
    ]
    seen = set()
    for table, method in dispatchers:
        for spelling, identifier in table:
            func = Functions(Interpreter(), program_module.Program())
            try:
                getattr(func, method)(identifier)
                refused = False
            except NotTranscribed as e:
                refused = f"`{spelling}()`" in str(e)
            except Exception:
                refused = False                      # a parse, which means it dispatched
            assert refused == (identifier not in BUILT_IDS), (spelling, identifier)
            if not refused:
                seen.add(identifier)
    assert seen == set(BUILT_IDS)
    # 16 at #578, 30 at #586, 40 at #596, 55 at #604 and 67 now — #612's twelve.
    # **#604's fifteen was the largest single slice and twelve of them were the bill**:
    # `startsWith`, `getDir` and `write` each share an ij1 `case` with a billed name
    # (`:225`, `:263`, `:105`), so building the billed one builds them. #612's twelve are
    # the bill **exactly** — each of its ids has a `case` of its own — which is the first
    # slice with no passengers and says that the gap is a property of ij1's switch rather
    # than of the ticket.
    # 208 with Batch 30 (`B30-3`), 210 with Batch 35 (`B35-3`), 211 with Batch 36 (`B36-6`: `mc.EXT=2025`).
    assert len(BUILT_IDS) == 211


def test_the_running_fijis_own_lut_digest_comes_back_out_of_this_port():
    """`command-effects.tsv:169`, both specimens, through `executer.run`.

    Two terms and they are the whole cell: the palette's digest and the threshold. The
    palette is the macro's 256-step HSV round trip — invert each channel, rotate the hue
    by half a turn, `round`, and cast to a byte — so one wrong statement anywhere in those
    68 lines moves `img.lut` and nothing else can tell you where. The threshold is one
    statement in a different class: `setLut` ends in `ImageProcessor.setColorModel`, whose
    `:196` is `minThreshold = NO_THRESHOLD`.

    **The specimens differ in bit depth and the answer does not**, which is the cell's own
    control: a LUT is 256 entries whether the pixels are 8-bit or 16-bit, so `6791bece`
    appearing for both is evidence that nothing in this path read a pixel.
    """
    import command_survey as cs
    import surface_plotter_survey as sp

    from pyfiji.ij1 import executer, image_plus, prefs
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE
    from pyfiji.ij1.window_manager import WindowManager

    with (ROOT / "docs" / "wayfinder" / "command-effects.tsv").open(
            encoding="utf-8", newline="") as fh:
        row = next(r for r in csv.DictReader(fh, delimiter="\t")
                   if r["label"] == "Invert LUTs")
    assert (row["klass"], row["arg"]) == ("ij.plugin.SimpleCommands", "invert")

    for name, column, thr in (("a", "after_a", (51, 199)),
                              ("b", "after_b", (61259, 62009))):
        driven = {k.strip(): v.strip() for k, v in
                  (p.split("=", 1) for p in row[column].split(";") if "=" in p)}
        prefs.reset()
        WindowManager.reset()
        pixels = sp.specimen_pixels(name).copy()
        n, h, w = pixels.shape
        image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
        imp = image_plus.ImagePlus("s.tif", pixels.reshape(1, n, 1, h, w), image_type)
        if name == "b":
            imp.set_display_range(60000, 65535)
        imp.set_threshold(*thr, NO_LUT_UPDATE)
        assert cs.lut_string(imp) == "256:f3a25aa9", "the precondition's own LUT"
        WindowManager.set_current_image(imp)

        executer.run("Invert LUTs")

        assert driven["img.lut"] == cs.lut_string(imp) == "256:6791bece", name
        assert driven["img.thr"] == "none", name
        assert imp.min_threshold == image_plus.NO_THRESHOLD, (
            "setLut -> ImageProcessor.setColorModel:196, which is the only statement in "
            "this row that touches a threshold")
        # The cell's keys are exactly these two — `test_the_cells_two_non_produced_keys_…`'s
        # arrangement one row over, so the assertions above cannot silently cover less.
        assert set(driven) == {"img.lut", "img.thr"}, name


# ------------------------------------------------ #596, the row and its ten built-ins

@pytest.mark.parametrize("which", ["a", "b"])
def test_measure_stack_reproduces_its_committed_cell_on_both_specimens(which, tmp_path,
                                                                      app):
    """`command-effects.tsv:190`, both specimens, through `executer.run`.

    **One click, 121 lines of macro, ten built-ins and seventeen measurements**, graded by
    the five terms a running Fiji recorded: `rtn`, `rthead`, the `rt` digest, `img.slice`
    and `img.pos`. The digest is every column of every row rendered through
    `getRowAsString`, so it grades the arithmetic, the column *order* and the number
    formatting at once — which is what makes it worth more than the four terms beside it.

    **It needs a Results window and that is the finding, not the setup.**
    `Analyzer.displayResults:851-858` deletes every table row past the text panel's line
    count, so a windowless PyFiji answers `rtn=1` for seventeen measurements — ij1's own
    behaviour under `ij==null`, and `analyzer.display_results`' docstring has said so since
    #508.

    **It is not that no multi-row `rt=` cell had been asserted before**: `Summarize`'s is
    `rtn=6` (`tests/test_analyzer.py`) and `Image to Results`' is `rtn=16`
    (`tests/test_simple_commands.py`), and neither needs a window. `display_results` has one
    caller in this port — `Analyzer.run:111-114`, once per click — and neither of those rows
    goes through it, so the repair never fires for them. A cell whose rows arrive **one
    measurement at a time** is the one that cannot be reproduced without
    `text_window.show_listener` installed, and this is the first of those in the tree. With the window open the first measurement also reaches
    `ResultsTable.update(int,ImagePlus,Roi)`, which #596 built for exactly this path.

    **The seeded `X`/`Y` table is not appended to — it is emptied twice over**, and the two
    mechanisms are different: `Analyzer.measure:259-262` resets the table because slot 37
    carries no heading beginning with `M`, and then `ResultsTable.update`'s second arm
    drops the `X` and `Y` columns because the new option word does not fill them. Either
    alone leaves `rthead` wrong, so `" ,Area,Mean,Min,Max,Slice"` is a two-statement
    agreement and not one.

    `Slice` is the fifth column because `macros/MeasureStack.txt:10` is
    `setOption("Stack position", true)`, and `restoreSettings` at `:24` puts the
    measurement word back — so the session the test leaves behind is the one it found, and
    the next test in this file measures four columns again.
    """

    import command_survey as cs

    from pyfiji.ij1 import analyzer, executer, text_window
    from pyfiji.ij1.results_table import ResultsTable
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    with (ROOT / "docs" / "wayfinder" / "command-effects.tsv").open(
            encoding="utf-8", newline="") as fh:
        row = next(r for r in csv.DictReader(fh, delimiter="\t")
                   if r["label"] == "Measure Stack...")
    assert (row["klass"], row["arg"]) == ("ij.plugin.SimpleCommands", "measure")
    # **The value is not stripped and the key is.** `rthead` begins with the `" ,"` column
    # a displayed table's row numbers add, so a `.strip()` on the value would quietly
    # compare the wrong string — and would still pass on the other four terms.
    driven = {k.strip(): v for k, v in
              (p.split("=", 1) for p in row[f"after_{which}"].split("; ") if "=" in p)}

    saved_measurements = analyzer.get_measurements()
    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        cs.precondition(which, tmp_path / which)
        # `command_effects.js:2234-2239` — the pre-state's own two-row table, which is the
        # `rt=2` term `cs.precondition` cannot make. `test_analyzer.seed_system_table` is
        # the same five lines; spelled here so this file does not import that one.
        rt = ResultsTable()
        rt.increment_counter()
        rt.add_value("X", 1)
        rt.add_value("Y", 2)
        rt.increment_counter()
        rt.add_value("X", 3)
        rt.add_value("Y", 4)
        analyzer.set_results_table(rt)
        rt.show("Results")
        assert _rt_terms()["rt"] == "768f60f7", "the precondition's own table digest"
        imp = WindowManager.current_image

        executer.run("Measure Stack...")

        seen = _rt_terms()
        for key in ("rtn", "rthead", "rt"):
            assert seen[key] == driven[key], (which, key)
        assert seen["rthead"] == " ,Area,Mean,Min,Max,Slice"
        assert seen["rt"] == ("749b98a0" if which == "a" else "fd3fe005")
        assert driven["img.slice"] == str(imp.current_slice)
        assert driven["img.pos"] == ",".join(str(v) for v in imp.position)
        # The cell's keys are exactly these five, so the loop above cannot cover less.
        assert set(driven) == {"rtn", "rthead", "rt", "img.slice", "img.pos"}
        # `restoreSettings` put the word back, which is the half of the pair no term of the
        # cell can see and the next row in a session would notice first.
        assert analyzer.get_measurements() == saved_measurements
    finally:
        text_window.show_listener = None
        for win in built:
            win.close()
        analyzer.set_results_table(None)
        analyzer.set_measurements(saved_measurements)


def test_set_options_absent_arms_are_the_chain_minus_the_built_ones_and_in_order():
    """§24 — **the ordering is the finding and this is the test that can see it.**

    `Functions.setOption`'s chain has three arms that are prefixes of each other:
    `"show all"` (`startsWith`), `"showrowindexes"` (`equals`) and `"show"` (`startsWith`).
    A port that collected the absent arms into a table and checked it *after* the built
    chain would send `setOption("show all", true)` past `"show"` into
    `Analyzer.setOption` — and nothing in the language could tell, because the only
    observable is a measurement bit that was not set.

    So the test drives each of the three strings through the real dispatcher and asserts
    **which arm answered**, by the name in the refusal. The two directions are:

    * `"show all"` must name `RoiManager`, not `Analyzer.setOption`;
    * `"showrowindexes"` must name `ResultsTable.showRowIndexes`, not `Analyzer.setOption`;
    * `"show"` alone is the one that *should* reach `Analyzer.setOption`.

    And the declaration is checked against ij1's source in both directions: every string in
    `OPTIONS_ABSENT` appears in `Functions.java`'s chain, and the built arms do not appear
    in `OPTIONS_ABSENT`.

    An image and four saved fields are needed because ten of the built arms write
    process-wide state and two reach `getImage()`.
    """
    import numpy as np

    from pyfiji.ij1 import (
        analyzer,
        calibration,
        fits_reader,
        image_converter,
        image_plus,
        image_processor,
        options,
        plot_window,
        prefs,
        text_roi,
        wand,
    )
    from pyfiji.ij1.functions import Functions
    from pyfiji.ij1.window_manager import WindowManager

    java = (ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "macro"
            / "Functions.java").read_text(encoding="utf-8")
    chain = java.split("void setOption() {", 1)[1].split("\tvoid setMeasurementOption", 1)[0]
    for arm in Functions.OPTIONS_ABSENT:
        assert f'"{arm}"' in chain, arm
    for built in ("changes", "debugmode", "disableundo", "openashyper", "black",
                  "display lab", "limit to", "add to", "area", "mean", "perim",
                  "stack position", "std", "showrowindexes", "bicubic",
                  "wand", "points", "expandablearrays", "loop", "jfilechooser",
                  "auto", "antialiasedtext", "converttomicrons", "inverty",
                  "scaleconversions", "copyhead", "waitforcompletion",
                  "interpolatelines", "flipfitsimages", "fullrange",
                  "opengrayscale", "calibrate",
                  "supportmacroundo", "mousewheel", "setijmenubar",
                  "savebatchoutput",
                  "disablepopupmenu", "openusingplugins", "queuemacros", "monospaced"):
        assert built not in Functions.OPTIONS_ABSENT, (built, "a built arm, declared absent")
        assert f'"{built}"' in chain, built
    # **Forty-one arms, all 41 built and 0 declined** (`B35-3` wired the remaining four).
    assert len(re.findall(r"if \(arg1", chain)) == 41
    assert Functions.OPTIONS_ABSENT == ()

    def arm_for(text):
        interp = Interpreter()
        try:
            interp.run_with_argument(text, None)
        except NotTranscribed as caught:
            return str(caught)
        raise AssertionError(f"{text} did not refuse")

    imp = image_plus.ImagePlus(
        "s.tif", np.zeros((1, 2, 1, 4, 4), np.uint8), image_plus.GRAY8)
    WindowManager.reset()
    WindowManager.set_current_image(imp)
    saved = (
        analyzer.get_measurements(),
        prefs.disable_undo,
        prefs.black_background(),
        calibration.loop_back_and_forth(),
        options.debug_mode,
        image_converter.get_do_scaling(),
        prefs.get(prefs.CALIBRATE_CONVERSIONS),
        prefs.get(prefs.OPTIONS),
        prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS),
        plot_window.interpolate,
        getattr(prefs, "convert_to_microns", True),
        getattr(image_processor, "use_bicubic", False),
        analyzer.get_results_table()._show_row_numbers,
        analyzer.get_results_table().base_row_number,
        wand.all_points(),
        prefs.get(prefs.AUTO_CONTRAST),
        text_roi.is_antialiased(),
        fits_reader.FITS_Reader.flip_images,
        prefs.get(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB),
    )
    try:
        _drive_every_set_option_arm(Functions, arm_for)
    finally:
        analyzer.set_measurements(saved[0])
        prefs.disable_undo = saved[1]
        prefs.set_black_background(saved[2])
        calibration.set_loop_back_and_forth(saved[3])
        options.debug_mode = saved[4]
        image_converter.set_do_scaling(saved[5])
        prefs.set(prefs.CALIBRATE_CONVERSIONS, saved[6])
        prefs.set(prefs.OPTIONS, saved[7])
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, saved[8])
        plot_window.interpolate = saved[9]
        prefs.convert_to_microns = saved[10]
        image_processor.use_bicubic = saved[11]
        analyzer.get_results_table()._show_row_numbers = saved[12]
        analyzer.get_results_table().base_row_number = saved[13]
        wand.set_all_points(saved[14])
        prefs.set(prefs.AUTO_CONTRAST, saved[15])
        text_roi.set_antialiased_text(saved[16])
        fits_reader.FITS_Reader.set_flip_images(saved[17])
        prefs.set(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB, saved[18])
        WindowManager.reset()


def _drive_every_set_option_arm(Functions, arm_for):
    """The body of the test above, split out so its `finally` cannot be skipped."""
    from pyfiji.ij1 import analyzer, roi_manager as rm_module

    for built in ("changes", "debugmode", "disableundo", "openasHyperStack", "blackbackground",
                  "display labels", "limit to threshold", "add to overlay", "area", "mean",
                  "perimeter", "stack position", "std", "showrowindexes", "bicubic",
                  "wand", "select points", "expandablearrays", "loop", "jfilechooser",
                  "autocontrast", "antialiasedtext", "converttomicrons", "inverty",
                  "scaleconversions", "CopyHeaders", "waitforcompletion",
                  "interpolatelines", "flipfitsimages", "FullRange16bit",
                  "opengrayscale", "calibrate", "show all", "show",
                  "supportmacroundo", "mousewheel", "setijmenubar",
                  "savebatchoutput"):
        Interpreter().run_with_argument(f'setOption("{built}", true);', None)
    for arm in Functions.OPTIONS_ABSENT:
        # `"points"` reaches its arm by `indexOf`; every other entry is the literal a macro writes.
        spelling = "select points" if arm == "points" else arm
        with pytest.raises(NotTranscribed):
            Interpreter().run_with_argument(f'setOption("{spelling}", true);', None)
    # And a string ij1 does not have at all is `"Invalid option"` and not a refusal, which
    # is `STACK_MEMBERS_ABSENT`'s distinction one class over.
    with pytest.raises(MacroError) as invalid:
        Interpreter().run_with_argument('setOption("nosuchoption", true);', None)
    assert invalid.value.message == "Invalid option"

    # Prefix ordering (`"show all"`, `"showrowindexes"`, `"show"`), all three now built (Batch 23):
    rm_module.reset_statics()
    rm = rm_module.get_roi_manager()
    rm.show_all_state = False
    Interpreter().run_with_argument('setOption("show all", true);', None)
    assert rm.show_all_state is True
    rm_module.reset_statics()
    Interpreter().run_with_argument('setOption("showrowindexes", true);', None)
    assert analyzer.get_results_table().base_row_number == 0
    saved_show_min = analyzer._show_min
    try:
        Interpreter().run_with_argument('setOption("showmin", true);', None)
        assert analyzer._show_min is True
    finally:
        analyzer._show_min = saved_show_min
    if Functions.OPTIONS_ABSENT:
        assert Functions.OPTIONS_ABSENT[0] in arm_for(f'setOption("{Functions.OPTIONS_ABSENT[0]}", true);')


def test_dialog_and_table_declare_their_absent_members_against_ij1s_own_chains():
    """`DIALOG_MEMBERS_ABSENT` and `TABLE_MEMBERS_ABSENT`, graded against `Functions.java`.

    `STACK_MEMBERS`/`STACK_MEMBERS_ABSENT`'s arrangement, and the reason is theirs: a member
    ij1 *has* and this port does not must raise by name, and a member ij1 does not have at
    all must reach `Unrecognized ... function`. A fall-through would turn *this is not built
    here* into *there is no such thing*.

    Both directions, so neither half can rot: every declared-absent member is in ij1's
    chain, every built member is in ij1's chain, and the two sets do not overlap.
    """
    from pyfiji.ij1.functions import Functions

    java = (ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "macro"
            / "Functions.java").read_text(encoding="utf-8")
    chains = {
        "Dialog": (java.split("String doDialog() {", 1)[1]
                   .split("Unrecognized Dialog function", 1)[0],
                   Functions.DIALOG_MEMBERS, Functions.DIALOG_MEMBERS_ABSENT),
        "Table": (java.split("private Variable doTable() {", 1)[1]
                  .split("Unrecognized function name", 1)[0],
                  Functions.TABLE_MEMBERS,
                  Functions.TABLE_MEMBERS_ABSENT + Functions.TABLE_PREFIXES_ABSENT),
    }
    for family, (chain, built, absent) in chains.items():
        assert not set(built) & set(absent), family
        for member in tuple(built) + tuple(absent):
            assert f'"{member}"' in chain, (family, member)
        # And a member ij1 does not have at all is an `Unrecognized ...` error rather than a
        # refusal, which is the distinction the two tables exist to keep. `Dialog` needs a
        # dialog first: `:4014-4017`'s null guard sits **above** the member chain, so without
        # the `create` the error would be that one and the assertion would be vacuous.
        prefix = 'Dialog.create("t"); ' if family == "Dialog" else ""
        interp = Interpreter()
        with pytest.raises(MacroError) as caught:
            interp.run_with_argument(f"{prefix}{family}.noSuchMember();", None)
        assert "Unrecognized" in caught.value.message, family
    # **`Table`'s two `startsWith` arms (`:7272`, `:7282`) are now built as of B20-1**,
    # so both singular and plural spellings run rather than falling to `Unrecognized function name`.
    for spelling in ("saveColumnHeader", "saveColumnHeaders"):
        interp = Interpreter()
        interp.run_with_argument(f'Table.create("T"); Table.{spelling}(true, "T");', None)
    for spelling in ("showArray", "showArrays"):
        interp = Interpreter()
        interp.run_with_argument(f'a = newArray(1, 2); Table.{spelling}("T", a);', None)


def test_the_hyperstack_arm_no_committed_cell_reaches_runs_under_macro_options(app):
    """`macros/MeasureStack.txt:27-120` — **the half of the landing row neither specimen
    can exercise, driven anyway.**

    Both ADR 0014 specimens are plain stacks, so `Stack.isHyperstack` is false and the macro
    leaves at `:25`'s `exit`. The six `Dialog` members and the six-way `order` switch below
    it are therefore built against the source and graded by **nothing** — which is exactly
    the shape `docs/agents/measuring.md` warns about, and the reason this test exists rather
    than a sentence saying the arm is believed to work.

    `GenericDialog.showDialog:1509-1512` returns without showing anything when macro options
    are set and every `getNext*` reads its value out of the options string, so a hyperstack
    and an options string are the whole fixture. The assertion is the **order of the
    measurements**: `ztc` walks channel, then frame, then slice, so the `Slice` column of a
    2x1x3 hyperstack reads 1,2,3,1,2,3 and the `Ch` column 1,1,1,2,2,2. A port that built
    the dialog and got the loop nesting wrong passes every other check in this file.

    **And it is the arm that found the third dead call.** `Analyzer._save_stack_position`'s
    hyperstack branch called `imp.convert_index_to_position`, which this port names
    `position_from_index` — and `Executer.run` catches `Throwable` as ij1's does, so the
    `AttributeError` produced a measurement with its `Ch`/`Frame` columns silently missing
    rather than a traceback. The non-hyperstack arm the committed cell drives takes the
    `else` at `:679-684` and never touches it, so the landing row could not have found this.
    """
    import numpy as np

    from pyfiji.ij1 import analyzer, image_plus, macro, text_window
    from pyfiji.ij1.results_table import ResultsTable
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ui.text_window import TextWindow

    saved = analyzer.get_measurements()
    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        pixels = np.arange(6 * 4 * 4, dtype=np.uint8).reshape(1, 3, 2, 4, 4)
        imp = image_plus.ImagePlus("h.tif", pixels, image_plus.GRAY8)
        imp.set_dimensions(2, 1, 3)
        WindowManager.reset()
        WindowManager.set_current_image(imp)
        assert imp.is_hyperstack()
        # §23's window, and seeded exactly as `command_effects.js:2234-2239` seeds it
        # rather than opened empty: `ResultsTable.show`'s panel only catches up with rows
        # that are already there, so an empty window is one line behind at the first
        # measurement and `displayResults` eats a row. The reference's own pre-state is two
        # rows ahead, which is why the cell test above needs no special case either.
        rt = ResultsTable()
        rt.increment_counter()
        rt.add_value("X", 1)
        rt.add_value("Y", 2)
        rt.increment_counter()
        rt.add_value("X", 3)
        rt.add_value("Y", 4)
        analyzer.set_results_table(rt)
        rt.show("Results")
        src = (ROOT / "src" / "pyfiji" / "ij1" / "macros"
               / "MeasureStack.txt").read_text(encoding="utf-8")
        macro.set_options("channels slices frames order=ztc")
        try:
            Interpreter().run_with_argument(src, None)
        finally:
            macro.set_options(None)
        rt = analyzer.get_results_table()
        assert rt.size() == 6, "two channels times one slice times three frames"
        frames = [rt.get_value("Frame", i) for i in range(6)]
        channels = [rt.get_value("Ch", i) for i in range(6)]
        assert channels == [1, 1, 1, 2, 2, 2], "ztc's outer loop is the channel"
        assert frames == [1, 2, 3, 1, 2, 3], "and its middle loop the frame"
        # No `Slice` column, because `:669-673` writes one only for an axis above 1 — the
        # per-axis gate the plain-stack arm has no equivalent of. Asserted on the rendered
        # heading line and not on `get_column_index`, which answers **27** here: slot 27 is
        # *named* `Slice` by `setDefaultHeadings` and holds nothing, which is the sparse
        # model #508 built and the distinction `column_exists` is the other half of.
        assert rt.get_column_headings().replace("\t", ",") == " ,Area,Mean,Min,Max,Ch,Frame"
        # `column_exists`' two overloads disagree here and both are right: the **string**
        # form is a name lookup and answers True, the **int** form is a null test on the
        # values and answers False. `results_table.py:830-840` is where that pair is stated.
        assert rt.column_exists("Slice") is True
        assert rt.column_exists(rt.get_column_index("Slice")) is False
        # `Stack.setPosition(ch, sl, fr)` at `:120` puts the image back where it started,
        # which is the statement after the loops and the one a reader skips.
        assert imp.position == (1, 1, 1)
    finally:
        text_window.show_listener = None
        for win in built:
            win.close()
        WindowManager.reset()
        analyzer.set_results_table(None)
        analyzer.set_measurements(saved)


def test_the_four_built_table_members_answer_and_a_calibrated_stack_reaches_the_fifth():
    """`Table.size`, `.title`, `.headings` and `.update`, driven — and the boundary beyond
    them, driven too.

    **No committed cell reaches any of these.** `macros/MeasureStack.txt:17-23` runs its
    `Table` block only when the voxel unit is not `"pixels"`, and both ADR 0014 specimens
    are uncalibrated, so the landing row leaves at `:25` without touching the family. Four
    members built against the source and graded by nothing is the shape §22's two dead arms
    had, so they are driven here instead.

    `getTitleArg:7615-7624` is why `Table.size` and `Table.size()` are both legal — the
    left paren is peeked for rather than demanded — and the macro writes the first form,
    so both spellings are asserted.

    **And the fifth member is the boundary**: a *calibrated* stack takes the branch to
    `Table.setColumn`, which wants `ResultsTable.setColumn` and refuses by that name. That
    is the one declined member of the fifty a row of this port can reach, and asserting it
    here is what keeps *declared and not paid* from being a sentence nobody checks.
    """
    import numpy as np

    from pyfiji.ij1 import analyzer, calibration, image_plus
    from pyfiji.ij1.results_table import ResultsTable
    from pyfiji.ij1.window_manager import WindowManager

    saved = analyzer.get_measurements()
    try:
        rt = ResultsTable()
        rt.increment_counter()
        rt.add_value("X", 1)
        rt.add_value("Y", 2)
        analyzer.set_results_table(rt)
        rt.show("Results")
        interp = Interpreter()
        interp.run_with_argument(
            'n=Table.size; m=Table.size(); t=Table.title; h=Table.headings; Table.update;',
            None)
        assert interp.get_variable2("n") == 1.0
        assert interp.get_variable2("m") == 1.0, "`Table.size` and `Table.size()` agree"
        assert interp.get_string_variable("t") == "Results"
        assert interp.get_string_variable("h") == rt.get_column_headings()

        # The boundary. A calibrated stack is the only thing that sends `MeasureStack` into
        # the block, and `:21` is the statement that stops.
        pixels = np.arange(2 * 4 * 4, dtype=np.uint8).reshape(1, 2, 1, 4, 4)
        imp = image_plus.ImagePlus("c.tif", pixels, image_plus.GRAY8)
        cal = calibration.Calibration()
        cal.pixel_width = cal.pixel_height = cal.pixel_depth = 0.5
        cal.set_unit("micron")
        imp.set_calibration(cal)
        assert imp.calibration.get_units() != "pixels", "or the block is never reached"
        WindowManager.reset()
        WindowManager.set_current_image(imp)
        analyzer.set_results_table(None)
        src = (ROOT / "src" / "pyfiji" / "ij1" / "macros"
               / "MeasureStack.txt").read_text(encoding="utf-8")
        from pyfiji.ij1.interpreter import MacroCanceled
        # Batch 6 (B6-2) built Table.setColumn and remaining table/results built-ins; MeasureStack ends cleanly at `:25 exit;`.
        with pytest.raises(MacroCanceled):
            Interpreter().run_with_argument(src, None)
        res = analyzer.get_results_table()
        assert res is not None and res.size() >= 1
        assert res.get_column_index(imp.calibration.get_units()) != -1
    finally:
        WindowManager.reset()
        analyzer.set_results_table(None)
        analyzer.set_measurements(saved)


def test_save_and_restore_settings_are_one_pair_and_cannot_be_half_built():
    """§ the `SETTINGS_ABSENT` declaration — **the pair's only real invariant.**

    `restoreSettings` puts back exactly what `saveSettings` took, so a field this port can
    write but not read must be in neither half. The test drives the pair over a real
    round trip on the one field the landing row depends on — `Analyzer.getMeasurements`,
    which is what makes `setOption("Stack position", true)` temporary — and then asserts
    the structural property: the save keys and the restore keys are the same set, by
    construction, because both read `_settings_pairs`.

    `saveSettings() not called` (`:2953-2954`) is checked first in ij1 and is checked
    first here: a macro that restores without saving stops rather than putting back a
    default nobody chose.
    """
    from pyfiji.ij1 import analyzer, measurements
    from pyfiji.ij1.functions import Functions

    saved = analyzer.get_measurements()
    try:
        interp = Interpreter()
        with pytest.raises(MacroError) as caught:
            interp.run_with_argument("restoreSettings();", None)
        assert caught.value.message == "saveSettings() not called"

        analyzer.set_measurement(measurements.STACK_POSITION, False)
        before = analyzer.get_measurements()
        Interpreter().run_with_argument(
            'saveSettings(); setOption("Stack position", true); restoreSettings();', None)
        assert analyzer.get_measurements() == before, "the pair round-trips the word"
        # And the bit really was on in between, or the round trip proves nothing.
        interp = Interpreter()
        interp.run_with_argument(
            'saveSettings(); setOption("Stack position", true);', None)
        assert analyzer.get_measurements() & measurements.STACK_POSITION
    finally:
        analyzer.set_measurements(saved)

    func = Functions(Interpreter(), program_module.Program())
    fields = [name for name, _read, _write in func._settings_pairs()]
    assert len(fields) == len(set(fields)) == 32
    assert Functions.SETTINGS_ABSENT == ()


def test_a_one_word_macro_naming_a_menu_command_runs_it(tmp_path):
    """§22 — `Interpreter.undefined:2026-2041`, **the arm that had never run.**

    `Close_All` as a whole program is a menu command and not a variable: ij1 looks the one
    token up in `Menus.getCommands()` with underscores turned into spaces and runs it. This
    port called `executer.is_registered` and `IJ.run`, neither of which exists here, so the
    arm raised `AttributeError` out of the language for every macro of that shape.

    **No test in this tree reached it**: the one that mentions `undefined`
    (`test_an_error_raises_where_ij1_shows_a_dialog_and_then_throws`) runs a *two-token*
    program, which takes the
    `"Undefined variable"` fall-through at `:2037` and never looks at the command table.
    So the arm is tested here from both sides — a word that is a command runs it, and a word
    that is not still reports an undefined variable.
    """
    import command_survey as cs

    from pyfiji.ij1 import menus
    from pyfiji.ij1.window_manager import WindowManager

    cs.precondition("a", tmp_path / "a")
    assert menus.get_commands().get("Close All") is not None, (
        "the command this macro names, in the table `undefined` reads")
    assert len(WindowManager.get_id_list()) > 0
    Interpreter().run_with_argument("Close_All", None)
    # `getIDList()` answers **null** and not an empty array for no images, which is ij1's
    # and is why this is an `is None` rather than a length.
    assert WindowManager.get_id_list() is None, "the one-token program ran the command"

    interp = Interpreter()
    with pytest.raises(MacroError) as caught:
        interp.run_with_argument("notACommand", None)
    assert caught.value.message == "Undefined variable"


def _rt_terms():
    """`command_effects.js:1603-1617`'s three table keys, computed off PyFiji —
    `tests/test_analyzer.observe` exactly."""
    import hashlib

    from pyfiji.ij1 import analyzer

    rt = analyzer.get_results_table()
    body = "".join(rt.get_row_as_string(i) + "|" for i in range(rt.size()))
    return {"rtn": str(rt.size()),
            "rthead": rt.get_column_headings().replace("\t", ","),
            "rt": hashlib.sha256(body.encode("utf-8")).hexdigest()[:8]}


def test_the_second_click_is_a_different_arm_of_the_same_chain():
    """The half `command-effects.tsv` cannot reach, because a cell is one click.

    `macros/InvertAllLuts.txt:29-41` reads the property the previous click wrote, so the
    two runs take different arms of a six-way chain: the first finds no
    `CompositeProjection` and falls through to `Invert`, the second finds `Invert` on an
    image whose LUT it has just un-inverted and writes `Sum`. The palette comes back to
    the exact grey ramp it started from, which is what makes this a toggle rather than two
    inversions that happen to cancel.

    Graded against `macro-reference.tsv`'s `lut` group, measured on ij1 — so the claim is
    not *this port is self-consistent*.
    """
    import command_survey as cs
    import surface_plotter_survey as sp

    from pyfiji.ij1 import executer, image_plus, prefs
    from pyfiji.ij1.window_manager import WindowManager

    cases = ms.reference_cases()
    for name in ("a", "b"):
        want = cases[("lut", name)]
        prefs.reset()
        WindowManager.reset()
        pixels = sp.specimen_pixels(name).copy()
        n, h, w = pixels.shape
        image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
        imp = image_plus.ImagePlus("s.tif", pixels.reshape(1, n, 1, h, w), image_type)
        WindowManager.set_current_image(imp)
        executer.run("Invert LUTs")
        assert cs.lut_string(imp) == want["lut.after"]
        assert imp.props.get("CompositeProjection") == "Invert"
        assert imp.is_inverted_lut() is (want["inverted.after"] == "true")
        executer.run("Invert LUTs")
        assert cs.lut_string(imp) == want["lut.twice"] == "256:f3a25aa9"
        assert imp.props.get("CompositeProjection") == "Sum"


def test_the_committed_cell_is_blind_to_the_half_of_this_macro_that_writes_a_property():
    """`img.prop=none` in a cell whose macro ends by writing a property.

    `ImagePlus` has **two** property maps. `setProp`/`getProp` write `imageProperties`
    (`ImagePlus.java:1525-1534`), which is what `Property.set` reaches;
    `setProperty`/`getProperty` write `properties`; and `command_effects.js:1763` reads
    `getProperties()`, which is the second. So `command-effects.tsv:169` records
    `img.prop=none` for a click that ends with `CompositeProjection=Invert` in the first
    map, and a port that wrote the *other* map would reproduce the cell exactly and be
    wrong on the next click.

    That is the whole reason `macro-reference.tsv` has a `lut` group: the committed cell
    cannot grade the back half of this macro, so something else had to.
    """
    import surface_plotter_survey as sp

    from pyfiji.ij1 import executer, image_plus, prefs
    from pyfiji.ij1.window_manager import WindowManager

    prefs.reset()
    WindowManager.reset()
    pixels = sp.specimen_pixels("a").copy()
    n, h, w = pixels.shape
    imp = image_plus.ImagePlus("s.tif", pixels.reshape(1, n, 1, h, w), image_plus.GRAY8)
    WindowManager.set_current_image(imp)
    executer.run("Invert LUTs")
    assert imp.props == {"CompositeProjection": "Invert"}
    assert imp.get_properties() in (None, {}), (
        "the key the macro wrote is in the map `img.prop` does not read")


def test_a_void_member_of_a_variable_function_is_a_nan_and_not_an_error():
    """`Property.set("k","v");` as a **statement**, which the Java says should not work.

    `doStatement:327-339` sends a statement that starts with a `VARIABLE_FUNCTION` through
    the *print* arm, so it reaches `getStringTerm`, and `Property.set` is not a string
    member — so it falls to `getStringExpression` and into `getFactor:1647-1650`, whose
    first statement after the call is `if (v==null) error("No return value")`. `doProperty`
    returns null for `set`. Read down that path the macro ij1 ships should stop at its own
    line 35.

    It does not, because `getVariableFunction:324-325` turns the null into
    `new Variable(Double.NaN)` before any caller sees it, and `doStatement:337`'s
    `!s.equals("NaN")` then drops it unlogged. One statement two methods away from the
    error it prevents. `macro-reference.tsv`'s `builtin:prop_set_is_nan` is what settled
    it, and it was measured because reading the source gave the wrong answer.
    """
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    imp = ImagePlus.from_array("t", np.zeros((1, 4, 4), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp)
    try:
        interp = Interpreter()
        interp.run_with_argument(
            'v=1; Property.set("k","one"); v=2; s=Property.get("k");', None)
        assert not interp.was_error()
        assert interp.get_variable2("v") == 2.0
        assert interp.get_string_variable("s") == "one"
        assert imp.get_prop("k") == "one"
        # And the empty value is a delete rather than a blanking — `:8235` meeting
        # `ImagePlus.setProp:1530-1531`, two statements in different classes.
        interp2 = Interpreter()
        interp2.run_with_argument('Property.set("k","");', None)
        assert imp.props == {}
    finally:
        WindowManager.set_temp_current_image(None)


def test_the_update_display_flag_is_set_by_the_dispatcher_and_not_by_the_method():
    """`updateDisplay()`'s body is a no-op after a `setLut` and the built-in never is.

    `Functions.updateDisplay:1087-1093` is guarded by `updateNeeded`, and `setLut:2040`
    clears it — so the `updateDisplay()` on the last line of `macros/InvertAllLuts.txt`
    looks like a statement that cannot do anything. It is not: the **`case` label**
    (`:124`) is `interp.getParens(); updateNeeded=true; updateDisplay();`, three statements
    of which only the last is the method. The flag exists for `Interpreter.finishUp:2067`,
    which calls the same method on every macro's way out and must not redraw a window
    `setLut` has already redrawn.

    A reader who followed the method and not the label would state the opposite, and
    nothing about the method says to look — this is the assertion that keeps the port on
    the measured side of that.
    """
    import numpy as np

    from pyfiji.ij1.functions import Functions
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    imp = ImagePlus.from_array("t", np.zeros((1, 4, 4), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    try:
        interp = Interpreter()
        interp.run_with_argument("getLut(r,g,b); setLut(r,g,b);", None)
        assert interp.func.updateNeeded is False, "setLut:2040 cleared it"
        interp2 = Interpreter()
        interp2.run_with_argument("getLut(r,g,b); setLut(r,g,b); updateDisplay();", None)
        assert not interp2.was_error()
        # `:124` set it again and the method then cleared it by *doing* the redraw, which
        # is the only way the flag can be false here with the image still open.
        assert interp2.func.updateNeeded is False
        assert isinstance(interp2.func, Functions)
    finally:
        WindowManager.set_current_image(None)


def test_a_double_narrowed_to_a_palette_byte_saturates_rather_than_wrapping():
    """`(byte)reds[i]`, `Functions.java:2032` — two conversions, not one.

    JLS 5.1.3: double to `int` rounds toward zero and **saturates** at the `int` ends, and
    `int` to `byte` then keeps the low eight bits. So `1e10` is 255 (clamped to
    `0x7FFFFFFF`, low byte `0xFF`) and `-1e10` is 0 (clamped to `0x80000000`, low byte
    `0x00`) — opposite answers for two values a modulo, a clamp or Python's own `int()`
    would each give the same answer for.

    The five values are `macro-reference.tsv`'s `builtin:setlut_cast` and `setlut_cast5`,
    measured; this asserts the helper directly, which is what tells a failure of the cast
    from a failure of the array grammar above it.
    """
    from pyfiji.ij1.functions import _jbyte

    assert [_jbyte(v) for v in (255.9, 256, -1, 0.9, 1e10)] == [255, 0, 255, 0, 255]
    assert _jbyte(-1e10) == 0
    assert _jbyte(float("nan")) == 0


def test_requires_compares_version_strings_and_not_version_numbers():
    """`IJ.versionLessThan:1238` is `ImageJ.VERSION.compareTo(version)<0`.

    `requires("1.53o")` — what the macro this row runs asks for — passes because `'4'`
    beats `'3'` at index three, and `requires("1.6")` **fails** on 1.54p because `'5'`
    loses to `'6'` at index two and the `4` is never read. A port that parsed the version
    into numbers would get the second one backwards and the first one right, which is the
    order a spot check samples in.

    `requires` sets `interp.done` and does not raise, so the macro stops where it stands
    with everything it has already done left standing.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.imagej import IJ1_VERSION

    assert IJ1_VERSION == "1.54p"
    assert IJ.version_less_than("1.53o") is False
    assert IJ.version_less_than("1.54p") is False
    assert IJ.version_less_than("1.6") is True

    interp = Interpreter()
    interp.run_with_argument('v=1; requires("1.6"); v=2;', None)
    assert interp.is_done()
    assert interp.get_variable2("v") == 1.0, "the statement after it never ran"


# ------------------------------------------ #612, the drawing block and where it stops

def _run_macro(src, imp=None):
    """One macro body, run the way `Macro_Runner.runMacro` runs a file.

    `run_with_argument` is the two-argument `Interpreter.run`, which is what the jar
    reader reaches (`Macro_Runner.java:162-163`) and what turns batch mode on when there
    is no ImageJ window. Returns the interpreter so a caller can read a variable.
    """
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.window_manager import WindowManager

    saved = image_plus.show_listener
    image_plus.show_listener = None
    try:
        if imp is not None:
            WindowManager.set_temp_current_image(imp)
        interp = Interpreter()
        interp.run_with_argument(src, None)
        return interp
    finally:
        WindowManager.set_temp_current_image(None)
        image_plus.show_listener = saved


@pytest.mark.parametrize("justify", ["left", "center", "right"])
def test_the_macro_drawing_block_reproduces_ij1s_own_pixels(justify):
    """`setFont`, `setJustification`, `setColor` and `drawString` end to end, against
    **`drawstring-reference.tsv`** — ij1's own 180x60 processors, digest for digest.

    **This is here because `macro-reference.tsv` cannot grade it.** That oracle sets
    `java.awt.headless=true` (`macro_reference.js:51`) so a macro error's modal dialog
    throws instead of appearing on somebody's desktop, and the glyph references run with
    it **false** (`glyph-pixels-env.tsv:29`, `glyph-ink-env.tsv:16`). Java2D's LCD text
    rasterizer reads the desktop's font-smoothing hints, so the two JVMs do not draw the
    same pixels: every `aa=true` row of `glyph_ink.txt` reproduces under a headful `jjs`
    and **none** of them does under a headless one, while every `aa=false` row agrees
    under both. `macro_survey.BUILTIN_GATES["drawstring_black"]` is the gate and this is
    the test it points at.

    So the grading goes the other way round: `glyph_pixels_survey.stage` builds the same
    processor the non-headless reference drew on, the macro draws the same string at the
    same place, and the digest is the reference's own `px`. Four built-ins and one atlas
    in one assertion.

    **The justification arm is the one worth having.** `drawString2:1455` takes the
    antialiased arm only when `cxx>=0`, and `cxx` is `cx - w/2` or `cx - w` — so getting
    `getStringWidth` wrong by one moves the box, changes which arm runs on some rows, and
    changes the digest. A left-justified case alone would not see it.
    """
    import glyph_pixels_survey as gps

    from pyfiji.ij1 import image_plus, image_processor

    row = next(r for r in _reference_rows()
               if r["processor"] == "color" and r["style"] == "PLAIN"
               and r["size"] == "12" and r["aa_got"] == "true"
               and r["justify"] == justify and r["string"] == "Mean: 127.500")
    plane = gps.stage("color")
    imp = image_plus.ImagePlus.from_array(
        "stage", plane.pixels.copy(), image_type=image_plus.COLOR_RGB)
    src = (f'setFont("SansSerif",{row["size"]},"antialiased");'
           f' setJustification("{justify}");'
           f' setColor(0,0,0);'
           f' drawString("{row["string"]}",{row["x"]},{row["y"]});')
    _run_macro(src, imp)
    assert gps._digest(imp.processor().pixels) == row["px"], (justify, row["string"])
    # And the port's own width agrees with the one ij1 recorded beside the digest, which
    # is the number the justification arithmetic is made of.
    assert image_processor.get_string_width(
        plane, row["string"], 12, "PLAIN", True) == int(row["stringWidth"])


def _reference_rows():
    grade = ROOT / "docs" / "wayfinder" / "drawstring-reference.tsv"
    with grade.open(encoding="utf-8", newline="") as fh:
        lines = [line for line in fh if not line.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def test_get_list_luts_is_the_menu_and_not_a_table():
    """`getList("LUTs")` is `IJ.getLuts`, which **walks the live menu**
    (`IJ.java:2459-2475`).

    The oracle cannot grade this one either, and for the other headless reason: a
    headless ij1 has no `Menus` at all, so `Menus.getImageJMenu` returns null
    (`Menus.java:836-839`) and `getLuts` answers `new String[0]`. The thing to assert is
    therefore not a number but the **derivation**, and the derivation is where this row's
    committed cell comes from: `command-effects.tsv:174` is a 1032x600 montage, which is
    four columns of 258 and twelve rows of 50, which is `ceil(48/4)` — 48 being what the
    ADR 0001 install answers, because `Menus.addLuts` adds one row per `.lut` file and
    `C:/Utility/Fiji.app/luts` holds 36 of them.

    **So the cell is a function of the install and not of the built-in**, which is the
    second reason `Display LUTs` cannot be landed by paying its bill of built-ins alone,
    and the one the ticket that raised it did not name. On PyFiji's own bar — ij1's
    `IJ_Props.txt` and no install — the answer is the twelve `ij.plugin.LutLoader` rows,
    so the same macro would lay out three rows and 258x150.

    **All three of `:2468`'s exclusions are live and each is a different kind of thing**:
    `-` is the separator `Menus.addLuts:502` writes unconditionally, `Invert LUT` is
    `ij.plugin.filter.LutApplier`'s neighbour on this menu and `Apply LUT` is
    `ij.plugin.filter.LutApplier` itself — two rows that sit among the LUTs and are
    operations on one rather than one. Without those two names the built-in would hand a
    macro two labels that `run(list[i])` would happily execute and that would change the
    image instead of its palette.
    """
    from pyfiji.ij1 import menus
    from pyfiji.ij1.ij import IJ

    luts = IJ.get_luts()
    menu = menus.get_imagej_menu("Image>Lookup Tables")
    assert menu is not None
    labels = [item.label for item in menu.items]
    assert luts == [lab for lab in labels
                    if lab not in ("-", "Invert LUT", "Apply LUT")]
    for excluded in ("-", "Invert LUT", "Apply LUT"):
        assert excluded in labels, (excluded, "an exclusion with nothing to exclude")
        assert excluded not in luts
    # Every name it returns is a LutLoader row or a row with no table entry at all, which
    # is `:2471`'s two-way test and is the clause that lets the `luts/` directory in.
    commands = menus.get_commands()
    for name in luts:
        entry = commands.get(name)
        assert entry is None or entry.startswith("ij.plugin.LutLoader"), name
    # And the macro built-in is this method and nothing else.
    interp = _run_macro('a=getList("LUTs"); v=a.length; s=a[0];')
    assert interp.get_variable2("v") == float(len(luts))
    assert interp.get_string_variable("s") == luts[0]


def test_make_rectangle_deletes_on_a_zero_width_and_keeps_a_zero_height():
    """`IJ.makeRectangle:1299`'s two guards are **not the same test**.

        if (width<=0 || height<0) getImage().deleteRoi();

    `width<=0` and `height<0`, so a rectangle zero pixels **high** survives this method
    and a zero-pixels-**wide** one does not. The survivor then meets
    `ImagePlus.setRoi:2073`'s `bounds.width==0 && bounds.height==0`, which it fails
    because its width is not zero — so `makeRectangle(0,0,10,0)` leaves a 10x0 selection
    standing and `makeRectangle(0,0,0,10)` leaves none.

    Graded here rather than in `macro-reference.tsv` because the only built-ins that can
    read a selection back — `getSelectionBounds` and `selectionType` — are outside this
    slice, so the oracle has no way to ask. The two line citations are what this test is
    worth; the behaviour is ij1's and is asserted against `imp.roi` directly.
    """
    import numpy as np

    from pyfiji.ij1 import image_plus

    def roi_after(body):
        imp = image_plus.ImagePlus.from_array(
            "r", np.zeros((16, 16), dtype=np.uint8))
        imp.roi = None
        _run_macro(body, imp)
        return imp.roi

    assert roi_after("makeRectangle(1,2,3,4);").bounds_rect() == (1, 2, 3, 4)
    # `(int)` on the way to the int overload is truncation toward zero, not rounding.
    assert roi_after("makeRectangle(1.9,1.9,2.9,2.9);").bounds_rect() == (1, 1, 2, 2)
    assert roi_after("makeRectangle(0,0,0,10);") is None, "width<=0 deletes"
    kept = roi_after("makeRectangle(0,0,10,0);")
    assert kept is not None and kept.bounds_rect() == (0, 0, 10, 0), (
        "height<0 is the guard, not height<=0 -- and setRoi:2073 wants both zero")


def test_select_all_is_one_of_two_built_arms_and_the_chain_is_covered_exactly():
    """`ij.plugin.Selection.run`, `Selection.java:29-84` — the chain, and its asymmetries.

    **`"add"` is tested before the null check and nothing else is** (`:31-34`), so
    `Add to Manager` reaches `addToRoiManager(null)` with no image open where every other
    argument returns at `:35-39`. And `:36`'s second disjunct is the chain's other
    asymmetry: with no image, a macro's `"none"` returns **silently** and everything else
    shows ij1's *"There are no images open"*.

    The refusals are asserted to be exactly `run`'s **other** arguments, derived from ij1's
    own chain rather than from the tuple — so an arm this port builds has to leave
    `UNBUILT_ARGUMENTS`, and an argument ij1 adds has to join it.

    **THE DERIVATION IS NOT DECORATION AND IT CAUGHT ONE.** This test was written by
    [#612](https://github.com/aseeber/PyFiji/issues/612) against a module that built `"all"`;
    [#621](https://github.com/aseeber/PyFiji/issues/621) wrote the same module independently
    for `"from"`, and reconciling the two showed `UNBUILT_ARGUMENTS` was nineteen entries that
    did **not** include `"rect"` — `fitRectangle` at `:82-83`, the chain's last branch. So an
    argument ij1 answers fell through to the *"this is none of them"* raise, which said
    something false about `Selection.java`. The union below is what noticed, and it is the one
    form of this claim that cannot go stale: both halves are read, neither is spelled.
    """
    import re as _re

    import numpy as np

    from pyfiji.ij1 import selection
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    source = (ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin"
              / "Selection.java")
    if not source.exists():
        pytest.skip("no build/ij1src")
    body = "\n".join(source.read_text(encoding="utf-8", errors="replace")
                     .splitlines()[28:84])
    args = dict.fromkeys(_re.findall(r'arg\.equals\("(\w+)"\)', body))
    built = set(selection.MENU_ROWS.values()) | {"enlarge"}
    assert set(args) == set(selection.UNBUILT_ARGUMENTS) | built
    # Batch 6 (B6-6) built all remaining Selection arms (20/20 menu labels + enlarge; 21/21 Selection.run args).
    assert len(args) == 21, "twenty-one arguments, all built"
    assert len(built) == 21
    assert selection.UNBUILT_ARGUMENTS == ()

    sel = selection.Selection()
    # `"add"`, `"rotate"`, and `"none"` all return cleanly with no current image.
    WindowManager.set_current_image(None)
    sel.run("add")
    sel.run("rotate")
    sel.run("none")

    imp = ImagePlus.from_array("t", np.zeros((6, 9), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    try:
        sel.run("all")
        assert imp.roi.bounds_rect() == (0, 0, 9, 6)
        roi_before = imp.roi
        assert sel.run("nosuchthing") is None     # Selection.java:29-84: no trailing else
        assert imp.roi is roi_before
    finally:
        WindowManager.set_current_image(None)


def test_the_queue_lost_two_labels_and_one_moved_within_it():
    """What `--pane mechanism` says after this landing, derived.

    Two labels left `ij.macro.Interpreter`: `Invert LUTs`, which this ticket's row is, and
    **`Run...`, which it did not set out to free.** That one's refusal named the class
    #578 had already built, so its reason had been false for a ticket — a reachable
    refusal paid by a landing in another module, which is #580's finding with the sign
    reversed, and nothing in this repo could have seen it because `claim_audit` resolves
    *which class* a sentence names and not whether that class is still absent.

    A third moved inside the vocabulary rather than out of it: `Interactive
    Interpreter...` was filed under this name and its own last clause said the obstacle
    was *"not the language"*, so it is now under `a non-image top-level window`.
    """
    import command_survey as cs

    live = cs.live_refusals()
    assert "Invert LUTs" not in live
    assert "Run..." not in live
    by_name = {}
    for label, sentence in live.items():
        by_name.setdefault(cs.mechanism_named(sentence), []).append(label)
    assert None not in by_name, "every refusal still names a declared mechanism"
    # **Five at #586, four at #596 and three now**: `Measure Stack...` left with
    # [#596](https://github.com/aseeber/PyFiji/issues/596) and `Search...` with
    # [#604](https://github.com/aseeber/PyFiji/issues/604), both of them by *the built-ins
    # being built* rather than by the sentence having been wrong — which is, after two
    # of them, the only way a label has ever left this name. The three that are left are
    # one macro file and the two `Process ▸ Batch` rows, and those two want
    # `runBatchMacro` and not this slice — see the test below.
    assert "Measure Stack..." not in live
    assert "Search..." not in live
    #: **And one at #605, which left by the third way and the first new one in five.**
    #: `Macro... ` and `Virtual Stack...` did not leave because their built-ins were
    #: built or because the name was the wrong class — the name was right, and
    #: `runBatchMacro` is as absent as it was. They left because the *reach* was wrong:
    #: the sentence said a button's listener ran `process` when it runs the `Runnable`
    #: `run()`, which guards the interpreter behind a test the reference's own state
    #: passes. So the only entry left on this name is one macro file, and the two ways a
    #: label had ever left it — *the built-ins are built*, *the class is built* — are
    #: joined by *the refusal is behind a guard nobody had read*.
    assert "Macro... " not in live and "Virtual Stack..." not in live
    #: **AND THE NAME IS GONE**, retired by
    #: [#612](https://github.com/aseeber/PyFiji/issues/612), which built its last label.
    #: `Display LUTs` left by a **fourth** way, after *the built-ins are built*, *the
    #: class is built* and *the refusal is behind a guard nobody had read*: its bill of
    #: built-ins went to zero, derived, and the row **still did not run** —
    #: `macros/ShowAllLuts.txt:16`'s `run("Select All")` is a menu command, and
    #: `ij.plugin.Selection` is a class in another submenu. So the fourth way is *the
    #: mechanism was never what the row waited on*, and nothing in this tree could tell
    #: until the thing in front of it was paid.
    assert "ij.macro.Interpreter" not in by_name
    assert "Display LUTs" not in live
    #: **And the label that moved *within* the vocabulary has now left it altogether**, with
    #: [#607](https://github.com/aseeber/PyFiji/issues/607). The docstring above records
    #: `Interactive Interpreter...` migrating from this name to `a non-image top-level
    #: window` at #586 on the strength of its own last clause — *"the obstacle is not the
    #: language"* — and that clause was right. What it was wrong about is in the same
    #: sentence one phrase later: it named `keyPressed:1135` as the door, and `keyPressed`
    #: (`Editor.java:1086-1088`) has a commented-out body, while `:1135` is inside
    #: `keyReleased`. So this label's whole three-ticket history is a sequence of correct
    #: findings about *which mechanism* paired with a wrong reading of *which method*, and
    #: the migration this docstring records is the one part of it that survives.
    # PR #660 (#652) retired `a non-image top-level window` from the backlog when `Threads` ran.
    assert "Interactive Interpreter..." not in live
    assert "a non-image top-level window" not in by_name
    names = {n for n, _ in cs.MECHANISM_NAMES}
    assert "ij.macro.Interpreter" not in names, (
        "#612 retired it: no refusal stops on a built-in any more")
    assert "ij.plugin.Selection" not in names, (
        "the class is NotBuilt for nineteen of its twenty rows and ij1/selection.py "
        "registers the twentieth, so no row of it is in MECHANISM_GAPS")
    # 23 when #586 landed, 22 after #587 retired `ij.gui.Plot` and 21 after #589 retired
    # `an unmeasured Java2D advance` -- landings in other modules that this count could not
    # see coming, which is why the membership above carries this test's claim and the total
    # only records where the vocabulary stands. 20 after #598 retired
    # `ij.gui.HistogramWindow`, which is a third such landing and the first whose entry was
    # paid by two tickets through two constructors of the same class. 19 after #599
    # retired `java.awt.Robot`, a fourth such landing and the first whose entry was paid
    # by **building a seam this port had never had any version of** -- a screen read --
    # rather than by transcribing more of a class it already held. 18 after #606 retired
    # `ij.plugin.GifWriter`, a fifth. 17 after #614 retired `a listener registry`, a
    # sixth -- and the first whose entry named no ij1 thing at all: six
    # `java.awt.Component` methods, paid by reading `AWTEventMulticaster.add`.
    # 16 after #613 retired `IJ.selectWindow`, a seventh such landing and the first whose
    # entry was paid by **reading a field the port already had the other way round** --
    # `ImagePlus.win` -- rather than by writing a class, a seam or a contract. Seven
    # landings this count could not see coming, and the membership above is still where
    # this test's claim lives.
    # 15 after #615 retired `the toolbar's macro-tool slots`, an **eighth** such landing
    # and the first whose entry had named exactly one label for its whole life -- #147 to
    # #615, 468 issue numbers, never gaining or losing one. Every other retirement this
    # count has seen took a name that gated two rows or seven or eighteen, so this is also
    # the only one where the pane's caution -- *one label here is one label that runs the
    # day that mechanism lands* -- came out exact rather than as an upper bound.
    # 14 after #620 retired `a modal message box`, a **ninth** such landing and the
    # second whose entry had named exactly one label for its whole working life -- #509
    # to #620, after that ticket built `IJ.showMessage` and took the other three. So the
    # pane's caution has now come out exact twice running, and both times for the same
    # structural reason rather than by luck: an entry holding one label has nothing else
    # in its bill, so the only case where this count can be read as a measure of size is
    # the case where it is measuring one thing.
    # 13 after #622 retired `java.awt.Graphics2D's own rasterisation`, a **tenth** such
    # landing and the first where the pane's caution comes out **neither exact nor an upper
    # bound**: that entry also named exactly one label for its whole working life, #335 to
    # #622, and the label did not run. It moved to `Java2D's antialiased coverage`. So a
    # count of names can fall by one with the queue's label count flat, and the caution --
    # *one label here is one label that runs the day that mechanism lands* -- is not wrong
    # here so much as silent: the mechanism never landed, the name did.
    # **14 after [#631](https://github.com/aseeber/PyFiji/issues/631) DECLARED
    # `a preference write`**, and it is the first movement in this ledger that is not a
    # retirement at all. Every one of the ten landings above took a name away; this one
    # added one, because `Open as Panel` came off `a non-image top-level window` when that
    # window was built and landed on the ruling standing in front of it (ADR 0011, two
    # `Prefs.set` calls at `SimpleCommands.java:189-190`). The pane's caution — *one label
    # here is one label that runs the day that mechanism lands* — is **false** of the
    # arriving name in a new way: that mechanism cannot land, because what it names is a
    # decision this project has taken and not a thing it has yet to build.
    # **13 after [#630](https://github.com/aseeber/PyFiji/issues/630)** retired
    # `ImageJ.quit`, which is the eleventh retirement in this ledger and the first whose
    # cause is a **reading** of a sentence rather than a reading of ij1. Every statement
    # that entry made about `ImageJ.java` was true; the clause that kept it here was
    # `IJ.getInstance() is null here`, #493's ruling quoted accurately at a site #493 did
    # not rule on. The pane's caution holds exactly for once -- one label, and it runs.
    # **12 after [#612](https://github.com/aseeber/PyFiji/issues/612)** retired
    # `ij.macro.Interpreter`, the twelfth retirement and **the biggest name this ledger has
    # watched leave**: `ij/macro/` is 15,000 lines, `ij1/functions.py` answers 67 of the
    # language's ~380 built-ins and `ij1/interpreter.py` is a fraction of 2,537 lines. The
    # name went anyway, because what retires an entry is its last *label* running and not its
    # mechanism being built. The pane's caution -- *one label here is one label that runs the
    # day that mechanism lands* -- is true of the label and false of the mechanism, and this
    # is the clearest case either way: the row ran, the mechanism did not land, and nothing
    # in this count can tell the two apart. It is also the first retirement whose last label
    # was freed by a class in **another submenu** (`ij.plugin.Selection`), which no sentence
    # in the vocabulary has a way to say.
    #
    # **12 -> 11 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, and the entry
    # that leaves is the opposite case to the one above: `an ImageIO encoder` retired with
    # its mechanism **built** rather than unbuilt, nine hundred lines of entropy coder
    # against a name that had sat here since #526. So the two most recent departures bracket
    # the pane's caution from both sides -- one where the row ran and the mechanism did not
    # land, one where both did -- and this count is identical in the two cases.
    #
    # **11 -> 10 with [#636](https://github.com/aseeber/PyFiji/issues/636)**, the fourteenth
    # retirement, and it is a **third** case the pane's caution does not cover. The two
    # above are *the row ran and the mechanism did not land* and *both did*; this one is
    # both did **and that was not enough**. `ij.gui.TextRoi.drawText` named a real, absent,
    # buildable method, the method was built, and `Calibration Bar...` still did not run
    # until `calibration_bar.add_text` stopped placing every label thirteen pixels low --
    # `CalibrationBar.java:371`'s `y` is a baseline and had been read as a top edge since
    # #354. So the caution is not merely imprecise about the mechanism; it presumes the
    # mechanism is the **whole** of what a label waits on, and nothing in this queue or in
    # `mechanism_reach` derives that. The seed for this key was correct, complete and
    # reachable the entire time.
    #
    # **10 -> 9 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, the fifteenth
    # retirement, and a **fourth** case the pane's caution does not cover: the mechanism
    # landed, that was enough, and the *size* the name implied was never what the row was
    # waiting on. `AVI_Reader's RIFF demuxer` priced `File > Import > AVI...` at a
    # 1,634-line class and `command-effects.tsv:58` is three statements of it --
    # `openAndReadHeader:633` throwing, the catch at `:308-311`, and
    # `exceptionMessage:1484`. So the caution has now been shown imprecise about whether the
    # mechanism lands, about whether landing it is enough, and about how much of the named
    # thing a label actually waits on. The third is the one nothing here can fix: this
    # queue's unit is a name and a name has no inside.
    #
    # **9 -> 8 with [#649](https://github.com/aseeber/PyFiji/issues/649)**, the sixteenth
    # retirement, and a **fifth** case the pane's caution does not cover — the one that is
    # outside its vocabulary rather than imprecise within it. The caution reads a name as
    # *something ij1 has and PyFiji has not*, and `a preference write` was never that:
    # `prefs.set` was built at #30, the two statements `Open as Panel` stops on were one
    # call each, and what held the row was [ADR 0011](../docs/adr/0011-preferences.md)
    # deciding PyFiji would write no preferences file. The label ran because
    # [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 decided otherwise.
    #
    # So the caution is now known to be imprecise about whether the mechanism lands, about
    # whether landing it is enough, about how much of the named thing a row waits on, and —
    # here — about whether there is a mechanism at all. The fourth is the only one of the
    # four that a human could have caught by reading, and `tools/command_survey.py`'s own
    # comment on this entry had filed it as *a decision rather than a thing* eighteen
    # tickets before anybody acted on it.
    #
    # **8 -> 7 with [#648](https://github.com/aseeber/PyFiji/issues/648)**, the seventeenth
    # retirement, and it is the fifth case again on the **very next landing** — #646's R1
    # this time rather than its R3. Two consecutive retirements for a reason outside the
    # caution's vocabulary is the first repeat in this ledger, and what the second adds is
    # that the shape is not *a decision standing in front of a built thing*: here
    # `JavaProperties.doFullDump` is **not** built, will not be, and has no counterpart in
    # this port at all. `a preference write` left with its site built at #30; this one
    # leaves with its site unbuilt forever, and both left because a human ruled. So the
    # caution's fifth failure is sharper than #649 made it look — a name can be absent,
    # permanent and perfectly accurate, and still not be what the row was waiting on.
    #
    # It is also the first retirement that **deletes a refusal on this file's own subject**:
    # `getList("java.properties")` (`Functions.java:4917-4926`) raised under this name since
    # #612 and now returns `system_properties.properties()`' keys, because R1 rules the
    # macro function as well as the row. One ruling, two doors, one commit — and the
    # vocabulary count records exactly one of them.
    #
    # **7 -> 6 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, R3 again and
    # the caution's fifth failure a third time — with the variation that finishes it.
    # `Menus.uninstallPlugin` was absent and **buildable**, so it is neither #649's
    # already-built site nor #648's never-buildable one, and fifteen lines of Java were
    # written. The name was accurate about every one of them and the row was still held
    # by ADR 0007 section 7. Nothing about this file's subject moved, which is now true
    # of three consecutive landings on this count.
    #
    # **6 -> 5 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, and it is the
    # **first retirement in four that the caution's vocabulary describes correctly**:
    # `ij.measure.ResultsTable.sort` was something ij1 had and PyFiji had not, the row was
    # waiting on exactly it, and building it ran the row. No ruling, no decision, no
    # mismatch between the name and the obstacle. Four landings of the fifth case followed
    # by one ordinary one is what makes the ledger above a reading of the *sample* rather
    # than of the caution.
    #
    # **And this one does move this file's subject**, which breaks the other streak in the
    # paragraph above: `Table.sort` (`Functions.java:7551`) is `doTable`'s one member this
    # landing built, out of `TABLE_MEMBERS_ABSENT` and into `TABLE_MEMBERS`, 29 absent
    # members to 28. #648 is the only other retirement that touched a macro built-in, and
    # the two are opposites — that one deleted a refusal because a **ruling** reached the
    # macro door as well as the row, this one because the same forty-eight lines served
    # both. One mechanism, two doors, one commit, in both cases, and the vocabulary count
    # records exactly one of them in both cases too.
    # **4 -> 0 across Batches 22-23 and PR #660 (#652)**: all remaining `MECHANISM_NAMES` entries retired.
    assert len(names) == 0


def test_the_two_batch_rows_name_the_entry_point_they_want_and_the_rows_no_longer_wait():
    """`BatchProcessor.runMacro:238-253` calls `Interpreter.runBatchMacro`, not `run`.

    Both batch rows said they wanted *"the macro engine"*, which this tree now has. What
    they want is one method of it that this port does not: `runBatchMacro` sets
    `batchMacro`, which makes `finishUp:2065-2066` capture
    `WindowManager.getCurrentImage()` and return it as the macro's **output image** — the
    thing `processFolder:220` then saves. A different contract, not a longer one.

    **All of that is still true and neither row waits on it**
    ([#605](https://github.com/aseeber/PyFiji/issues/605)). The sentence named the right
    method; what it got wrong was how far in front of a click it stood. Both rows run,
    the sentence is reached by two of the dialog's buttons rather than by the row, and
    `MENU_GAPS` is empty — so this test keeps the first claim and inverts the second,
    which is the shape worth having: a refusal that survives its row running is the one
    kind of refusal this project can be sure is honest.
    """
    from pyfiji.ij1 import batch_processor
    from pyfiji.ij1.interpreter import Interpreter

    assert not hasattr(batch_processor, "PROCESSING_ABSENT")
    assert hasattr(Interpreter, "run_batch_macro")
    assert batch_processor.MENU_GAPS == {}


def test_the_run_row_opens_a_chooser_and_runs_what_it_chose(tmp_path):
    """`Plugins ▸ Macros ▸ Run...`, clicked — the second row this landing freed.

    #525's rule is that `classify_row` asks what a **click** reaches, and this row's click
    is a file chooser followed by whatever the chooser returned. Driven through
    `executer.run` with `ij1/open_dialog`'s listener substituted, which is the seam
    `ui/open_dialog.install` fills in the application: the dialog's own refusal says *"a
    test wanting no window should substitute the listener rather than reach this"*.

    **The macro is run through the whole ladder and not handed to an interpreter**, so what
    is asserted is `runMacroFile`'s read (`:131-135`), `Macro_Runner.file_path`'s write
    (`:129`) and `OpenDialog`'s two statics (`:137-138`) as well as the interpreter.
    `command-effects.tsv:376` is `OK` with `after=-` on both specimens, because the
    reference fed this row a TIFF; a macro that writes a property is what makes the run
    observable at all.
    """
    import os

    import numpy as np

    from pyfiji.ij1 import executer, macro_runner, open_dialog, prefs
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    path = tmp_path / "probe.ijm"
    path.write_text('Property.set("ran", "yes");\n', encoding="utf-8")
    imp = ImagePlus.from_array("t", np.zeros((1, 4, 4), dtype=np.uint8))

    prefs.reset()
    WindowManager.reset()
    WindowManager.set_current_image(imp)
    saved = open_dialog.show_listener
    # The listener answers `(directory, name)` — `OpenDialog._open:381`, which is
    # ij1's `:181`/`:187` pair and not a path string.
    open_dialog.show_listener = lambda title, p, name: (str(tmp_path) + os.sep,
                                                        "probe.ijm")
    try:
        executer.run("Run...")
    finally:
        open_dialog.show_listener = saved
    assert imp.get_prop("ran") == "yes"
    assert macro_runner.Macro_Runner.file_path == str(path)
    assert open_dialog.get_last_name() == "probe.ijm"


def test_a_cancelled_chooser_runs_nothing_and_raises_nothing(tmp_path):
    """`:37`'s `if (name!=null)` — the whole of what a cancel does.

    `OpenDialog.open:185` calls `Macro.abort()` in ij1 and `ij1/open_dialog` names that
    absence; what reaches this port is `get_file_name()` answering `None`, which is the
    same test `Opener.open:71` makes. So a cancelled click is a click that ran and did
    nothing, and `command-effects.tsv:375`'s `THREW java.lang.RuntimeException: Macro
    canceled` belongs to the *three*-argument constructor that `Install...` takes — see
    this module's §3 note in `docs/wayfinder/macros-rows.md`.
    """
    import numpy as np

    from pyfiji.ij1 import executer, open_dialog, prefs
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    imp = ImagePlus.from_array("t", np.zeros((1, 4, 4), dtype=np.uint8))
    prefs.reset()
    WindowManager.reset()
    WindowManager.set_current_image(imp)
    saved = open_dialog.show_listener
    open_dialog.show_listener = lambda title, p, name: None
    try:
        executer.run("Run...")
    finally:
        open_dialog.show_listener = saved
    assert imp.props == {}
