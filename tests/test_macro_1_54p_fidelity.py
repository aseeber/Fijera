"""IJ1 1.54p macro-language fidelity pins (brief W4-2).

Each case is a behaviour measured in headless IJ1 1.54p through
`benchmarks/ij_conformance.run_ij1_source` and cited to its source line.
"""
from __future__ import annotations

import os

import pytest

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError


def _macro_path(p) -> str:
    return str(p).replace("\\", "/")


# ---------------------------------------------------------------------------
# `print(f, s)` line endings — Functions.java:3673-3677, :4526-4530
# ---------------------------------------------------------------------------

def test_file_print_writes_trailing_newline_raw_and_println_uses_line_separator(tmp_path):
    out = tmp_path / "w.tsv"
    Interpreter().run_with_argument(
        f'f = File.open("{_macro_path(out)}");'
        'print(f, "a\\tb");'           # :3676-3677 -> PrintWriter.println: line.separator
        'print(f, "c\\td\\n");'        # :3674-3675 -> PrintWriter.print: the `\n` raw
        'File.close(f);',
        None,
    )
    assert out.read_bytes() == b"a\tb" + os.linesep.encode() + b"c\td\n"


def test_file_open_keeps_utf8_encoding(tmp_path):
    out = tmp_path / "u.txt"
    Interpreter().run_with_argument(
        f'f = File.open("{_macro_path(out)}"); print(f, "µm\\n"); File.close(f);',
        None,
    )
    assert out.read_bytes() == "µm\n".encode()


# ---------------------------------------------------------------------------
# IJ.redirectErrorMessages — Functions.java:6689-6690 (`interp.getParens()`)
# ---------------------------------------------------------------------------

def test_ij_redirect_error_messages_takes_no_argument():
    try:
        Interpreter().run_with_argument("IJ.redirectErrorMessages;", None)
        assert IJ.redirecting_error_messages() is True
        IJ.redirect_error_messages(False)
        Interpreter().run_with_argument("IJ.redirectErrorMessages();", None)
        assert IJ.redirecting_error_messages() is True
        IJ.redirect_error_messages(False)
        with pytest.raises(MacroError) as exc:
            Interpreter().run_with_argument("IJ.redirectErrorMessages(true);", None)
        assert exc.value.message == "')' expected"
        assert "<true>" in exc.value.line
    finally:
        IJ.redirect_error_messages(False)


# ---------------------------------------------------------------------------
# Built-ins 1.54p calls without parens — each `()` form measured in headless IJ1
# 1.54p failing with exactly this message, line and token marker.
# ---------------------------------------------------------------------------

_PLOT = 'Plot.create("p", "x", "y", newArray(1,2), newArray(1,2));\n'


@pytest.mark.parametrize("source, message, line_number, marked", [
    # Functions.java:4399-4401 — `getDefaultDir` arm consumes no parens.
    ('d = File.getDefaultDir();\n',
     "Number or numeric function expected", 1, "d = File . getDefaultDir ( <)> ;"),
    # Functions.java:2279-2280 — `objectCount` arm consumes no parens.
    (_PLOT + 'n = Plot.objectCount();\n',
     "Number or numeric function expected", 2, "n = Plot . objectCount ( <)> ;"),
    # Functions.java:2333-2335 — `appendToStack` arm consumes no parens.
    (_PLOT + 'Plot.appendToStack();\n',
     "Number or numeric function expected", 2, "Plot . appendToStack ( <)> ;"),
    # Functions.java:286-288 — `getStringFunction` has no CHARAT case; only the
    # method form exists (Interpreter.java:1749, :2000-2004).
    ('s = "abc";\nch = charAt(s, 1);\n',
     "String function expected", 2, "ch = <charAt> ( s , 1 ) ;"),
])
def test_paren_and_free_forms_are_rejected(source, message, line_number, marked):
    with pytest.raises(MacroError) as exc:
        Interpreter().run_with_argument(source, None)
    assert exc.value.message == message
    assert exc.value.line_number == line_number
    assert exc.value.line.strip() == marked


def test_bare_and_method_forms_run(tmp_path):
    d = _macro_path(tmp_path)
    interp = Interpreter()
    interp.run_with_argument(
        f'File.setDefaultDir("{d}");\n'
        'dd = File.getDefaultDir;\n'
        + _PLOT +
        'n = Plot.objectCount;\n'
        'Plot.appendToStack;\n'
        's = "abc";\n'
        'ch = s.charAt(1);\n',
        None,
    )
    assert interp.get_string_variable("dd") == d + "/"
    assert interp.get_variable2("n") == 1.0
    assert interp.get_string_variable("ch") == "b"


# ---------------------------------------------------------------------------
# `&&` / `||` do not short-circuit — Interpreter.java:1140-1155
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("op, lhs", [("&&", "false"), ("||", "true")])
def test_logical_operators_evaluate_both_sides(op, lhs):
    # Measured in headless IJ1 1.54p: "Index (5) out of 0-0 range in line 2",
    # i.e. the RHS runs even when the LHS already decides the result.
    with pytest.raises(MacroError) as exc:
        Interpreter().run_with_argument(
            f'a = newArray(1);\nif ({lhs} {op} a[5] == 1) print("t");\n', None
        )
    assert exc.value.message == "Index (5) out of 0-0 range"
    assert exc.value.line_number == 2
