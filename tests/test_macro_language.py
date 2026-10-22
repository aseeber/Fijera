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
    # #586's three groups. `cases.lut` has no env key because the two specimens are
    # ADR 0014's and are named in the script rather than counted.
    assert (env["cases.jar"], env["cases.builtin"]) == ("4", "61")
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


def test_the_three_remaining_interpreter_labels_in_simple_commands_want_a_macro_file():
    """Acceptance criterion 2, for the labels that re-read and did not move.

    **Four when #578 wrote this and three now**, because
    [#586](https://github.com/aseeber/PyFiji/issues/586) built `invert`'s whole bill. The
    other three are still one statement each — `IJ.runMacroFile("ij.jar:Name")` — and what
    they wait on is no longer `Macro_Runner.runMacroFromIJJar`, which is built, but the
    built-ins their macro file uses. `test_each_jar_refusal_names_exactly_the_built_ins_its_macro_calls`
    derives those from the jar rather than trusting the sentence's list.
    """
    from pyfiji.ij1 import simple_commands

    three = {"search", "display", "measure"}
    assert three <= set(simple_commands.NOT_TRANSCRIBED)
    assert "invert" not in simple_commands.NOT_TRANSCRIBED, (
        "the sentence is paid and deleted rather than kept struck through — #573's rule: "
        "a refusal sentence carried by no label is outside every oracle this repo has")
    for key in sorted(three):
        sentence = simple_commands.NOT_TRANSCRIBED[key]
        assert "ij.macro.Interpreter" in sentence, key
        assert "runMacroFile" in sentence, key
        assert "which is built" in sentence, key


# ------------------------------------------------- #586, the row and its eight built-ins

IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")

#: The four macros `ij.jar` ships that back a menu row, and the `NOT_TRANSCRIBED` key each
#: one's label refuses under — `None` where the row runs. Derived against the jar below.
JAR_MACROS = {"InvertAllLuts": None, "ShowAllLuts": "display",
              "MeasureStack": "measure", "Search": "search"}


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
            name, "exactly the macro this row runs has a non-ASCII byte in it")
    committed = pathlib.Path(macro_runner.MACROS_DIR) / "InvertAllLuts.txt"
    assert committed.read_bytes() == _jar_macro("InvertAllLuts")
    # And the port's own decode gives the characters the author wrote, not ij1's.
    text = io.open(committed, encoding=macro_runner.MACRO_CHARSET, newline="").read()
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
            assert missing == [], (name, "the landing row's bill is paid in full")
            continue
        sentence = simple_commands.NOT_TRANSCRIBED[key]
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
            except Exception:                        # noqa: BLE001 — any other failure is
                refused = False                      # a parse, which means it dispatched
            assert refused == (identifier not in BUILT_IDS), (spelling, identifier)
            if not refused:
                seen.add(identifier)
    assert seen == set(BUILT_IDS)
    assert len(BUILT_IDS) == 30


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
    import surface_plotter_survey as sp

    import command_survey as cs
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
    import surface_plotter_survey as sp

    import command_survey as cs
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
    assert set(by_name["ij.macro.Interpreter"]) == {
        "Macro... ", "Virtual Stack...", "Display LUTs", "Search...", "Measure Stack..."}
    assert "Interactive Interpreter..." in by_name["a non-image top-level window"]
    names = {n for n, _ in cs.MECHANISM_NAMES}
    assert "ij.macro.Interpreter" in names, (
        "the name keeps its entry because five labels are still behind it")
    # 23 when #586 landed, 22 after #587 retired `ij.gui.Plot` and 21 after #589 retired
    # `an unmeasured Java2D advance` -- landings in other modules that this count could not
    # see coming, which is why the membership above carries this test's claim and the total
    # only records where the vocabulary stands.
    assert len(names) == 21


def test_the_two_batch_rows_name_the_entry_point_they_want_and_not_the_class():
    """`BatchProcessor.runMacro:238-253` calls `Interpreter.runBatchMacro`, not `run`.

    Both batch rows said they wanted *"the macro engine"*, which this tree now has. What
    they want is one method of it that this port does not: `runBatchMacro` sets
    `batchMacro`, which makes `finishUp:2065-2066` capture
    `WindowManager.getCurrentImage()` and return it as the macro's **output image** — the
    thing `processFolder:220` then saves. A different contract, not a longer one.
    """
    from pyfiji.ij1 import batch_processor

    sentence = batch_processor.PROCESSING_ABSENT
    assert "runBatchMacro" in sentence
    assert "Macro_Runner.runMacro and the built-ins under it are built" in sentence
    assert set(batch_processor.MENU_GAPS) == {"Macro... ", "Virtual Stack..."}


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
