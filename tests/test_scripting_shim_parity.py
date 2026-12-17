"""Edge-case contracts for the scripting parameter parser, macro translator and ij shim."""

from __future__ import annotations

import subprocess
import sys

import pytest

from pyfiji.ext import scripting


def test_unknown_parameter_type_is_kept_verbatim_with_its_default() -> None:
    inputs, outputs = scripting.parse_script_parameters("#@ Frobnicate(value=3) thing\n")
    assert outputs == []
    assert len(inputs) == 1
    assert inputs[0]["name"] == "thing"
    assert inputs[0]["type"] == "Frobnicate"
    assert inputs[0]["default"] == 3


def test_unknown_parameter_type_without_default_runs_as_none() -> None:
    out = scripting.run_fiji_python("#@ Frobnicate thing\n#@output r\nr = thing\n")
    assert out == {"r": None}


def test_malformed_int_default_raises_value_error() -> None:
    with pytest.raises(ValueError):
        scripting.parse_script_parameters("#@ int(value=abc def) n\n")


def test_string_default_with_spaces_and_extra_attrs_parse() -> None:
    inputs, _ = scripting.parse_script_parameters("#@ String(value=abc def) n\n")
    assert inputs[0]["default"] == "abc def"
    inputs, _ = scripting.parse_script_parameters("#@ int(min=1, max=5, value=3) n\n")
    assert inputs[0]["attrs"] == {"min": 1, "max": 5, "value": 3}
    assert inputs[0]["default"] == 3


def test_unclosed_attribute_parenthesis_declares_nothing() -> None:
    assert scripting.parse_script_parameters("#@ int(value=\n") == ([], [])


def test_declared_output_never_assigned_is_none() -> None:
    assert scripting.run_fiji_python("#@output ghost\nx = 1\n") == {"ghost": None}


def test_macro_nested_parentheses_compile() -> None:
    py = scripting.macro_to_python("x = abs(max((1+2)*3, min(4,(5))));\nprint(x);\n")
    compile(py, "<macro>", "exec")
    assert "min(4,(5))" in py.replace(" ", "")


def test_macro_string_literal_punctuation_survives() -> None:
    py = scripting.macro_to_python(
        'var s = "a;b // c \\"q\\"";\nprint(s);\nprint(s + ";");\n'
    )
    code = compile(py, "<macro>", "exec")
    assert 'a;b // c "q"' in code.co_consts
    assert ";" in code.co_consts


def test_run_fiji_python_restores_preexisting_ij_entries_when_script_raises() -> None:
    mine = object()
    top = object()
    saved = {k: sys.modules.get(k) for k in ("ij", "ij.mine")}
    sys.modules["ij"] = top  # type: ignore[assignment]
    sys.modules["ij.mine"] = mine  # type: ignore[assignment]
    try:
        with pytest.raises(ValueError):
            scripting.run_fiji_python("from ij import IJ\nraise ValueError('boom')\n")
        assert sys.modules["ij"] is top
        assert sys.modules["ij.mine"] is mine
        assert "ij.IJ" not in sys.modules
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_scripting_work_imports_no_qt() -> None:
    code = (
        "import sys\n"
        "from pyfiji.ext import scripting\n"
        "scripting.parse_script_parameters('#@ int n\\n')\n"
        "scripting.macro_to_python('x = 1;')\n"
        "scripting.run_fiji_python('from ij import IJ\\n')\n"
        "print('PySide6' in sys.modules)\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert res.stdout.strip() == "False"
