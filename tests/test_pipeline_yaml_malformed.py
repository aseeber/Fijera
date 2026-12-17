"""Malformed-input and round-trip contracts for the pipeline YAML subset parser.

Pure offline, no Qt. Complements tests/test_pipeline_b39.py.
"""

from __future__ import annotations

import subprocess
import sys

import pytest

from pyfiji.ext.pipeline import (
    _format_yaml_scalar,
    _load_yaml_subset,
    _parse_yaml_scalar,
    _strip_inline_comment,
    load_pipeline,
    save_pipeline,
)

# --- tabs -------------------------------------------------------------------


def test_leading_tab_in_indentation_raises():
    with pytest.raises(ValueError, match="Tabs"):
        _load_yaml_subset("a:\n\tb: 1\n")


def test_mixed_space_tab_indentation_raises():
    with pytest.raises(ValueError, match="Tabs"):
        _load_yaml_subset("a:\n  \tb: 1\n")


def test_tab_after_colon_is_accepted():
    assert _load_yaml_subset("key:\tvalue\n") == {"key": "value"}


# --- quotes and comments ----------------------------------------------------


def test_unbalanced_double_quote_returns_raw_string():
    assert _parse_yaml_scalar('"abc') == '"abc'
    assert _load_yaml_subset('k: "abc\n') == {"k": '"abc'}


def test_unbalanced_single_quote_returns_raw_string():
    assert _parse_yaml_scalar("'abc") == "'abc"


def test_hash_inside_quotes_survives_strip():
    assert _strip_inline_comment('k: "a # b"') == 'k: "a # b"'
    assert _strip_inline_comment("k: 'a # b'") == "k: 'a # b'"


def test_unquoted_hash_comment_is_stripped():
    assert _strip_inline_comment("k: v  # note") == "k: v"
    assert _strip_inline_comment("# whole line") == ""
    assert _load_yaml_subset("k: v # note\n") == {"k": "v"}


def test_hash_without_preceding_space_is_kept():
    assert _strip_inline_comment("k: a#b") == "k: a#b"


def test_quoted_hash_loads_through_parser():
    assert _load_yaml_subset('k: "x # y"\nj: \'p # q\'\n') == {"k": "x # y", "j": "p # q"}


# --- empty documents --------------------------------------------------------


@pytest.mark.parametrize("text", ["", "\n\n", "# only a comment\n", "---\n...\n", "  # c\n# d\n"])
def test_empty_or_comment_only_document_is_empty_dict(text):
    assert _load_yaml_subset(text) == {}


def test_load_pipeline_on_empty_yaml_file_returns_empty_dict(tmp_path):
    p = tmp_path / "empty.yaml"
    p.write_bytes(b"")
    assert load_pipeline(p) == {}
    c = tmp_path / "comment.yml"
    c.write_bytes(b"# nothing\n")
    assert load_pipeline(c) == {}


def test_non_mapping_root_raises():
    with pytest.raises(ValueError, match="mapping"):
        _load_yaml_subset("- a\n- b\n")


# --- duplicate keys ---------------------------------------------------------


def test_duplicate_keys_last_wins():
    assert _load_yaml_subset("a: 1\nb: 2\na: 3\n") == {"a": 3, "b": 2}


# --- case-insensitive scalars ----------------------------------------------


@pytest.mark.parametrize("raw", ["none", "None", "NONE", "~", "null", "Null", "NULL"])
def test_null_scalars(raw):
    assert _parse_yaml_scalar(raw) is None


@pytest.mark.parametrize("raw,expected", [("True", True), ("true", True), ("TRUE", True),
                                           ("False", False), ("FALSE", False), ("false", False)])
def test_bool_scalars(raw, expected):
    assert _parse_yaml_scalar(raw) is expected


# --- save -> load round trip ------------------------------------------------

SPECIAL_STRINGS = [
    "true", "false", "True", "1e3", "123", "-5", "1.5", "null", "~", "none",
    "a: b", "x #y", "back\\slash", "line1\nline2", "  lead", "trail  ", " both ",
    "", "#start", "- dash", "[br]", "{cu}", "ends:", 'say "hi"', "tab\there",
]
APOSTROPHE = "it's"


@pytest.mark.parametrize("fmt", ["yaml", "yml"])
def test_special_strings_round_trip(tmp_path, fmt):
    spec = {"name": "p", "values": SPECIAL_STRINGS, "steps": [{"id": s, "op": s} for s in SPECIAL_STRINGS]}
    path = save_pipeline(spec, tmp_path / f"p.{fmt}")
    assert load_pipeline(path) == spec


@pytest.mark.parametrize("s", SPECIAL_STRINGS)
def test_special_string_scalar_value_round_trip(tmp_path, s):
    path = save_pipeline({"k": s}, tmp_path / "s.yaml")
    assert load_pipeline(path) == {"k": s}


def test_apostrophe_scalar_value_round_trips(tmp_path):
    path = save_pipeline({"k": APOSTROPHE}, tmp_path / "a.yaml")
    assert load_pipeline(path) == {"k": APOSTROPHE}


def test_apostrophe_in_inline_list_item_characterization(tmp_path):
    # Current behavior: the writer leaves "it's" unquoted and the inline-list
    # splitter treats the apostrophe as an opening quote, swallowing the comma.
    path = save_pipeline({"v": ["a", APOSTROPHE, "b"]}, tmp_path / "a.yaml")
    assert load_pipeline(path) == {"v": ["a", "it's, b"]}


def test_apostrophe_in_unquoted_key_characterization(tmp_path):
    # Current behavior: the unquoted key `it's` hides its own colon from
    # _find_key_colon, so the loader refuses the line.
    path = save_pipeline({APOSTROPHE: 1}, tmp_path / "a.yaml")
    with pytest.raises(ValueError, match="Expected 'key: value'"):
        load_pipeline(path)


def test_special_string_keys_round_trip(tmp_path):
    spec = {s: i for i, s in enumerate(SPECIAL_STRINGS) if s}
    path = save_pipeline(spec, tmp_path / "k.yaml")
    assert load_pipeline(path) == spec


def test_finite_numbers_and_types_round_trip(tmp_path):
    spec = {
        "f": 1.5, "small": 1e-07, "big": 1e20, "neg": -0.25, "zero": 0.0,
        "i": 42, "t": True, "n": None, "lst": [1, 2.5, "x", False, None],
        "steps": [{"id": "a", "params": {"sigma": 2.0, "flag": True}}],
    }
    path = save_pipeline(spec, tmp_path / "n.yaml")
    out = load_pipeline(path)
    assert out == spec
    assert type(out["f"]) is float and type(out["i"]) is int and type(out["t"]) is bool


def test_nan_inf_characterization():
    # Current behavior: non-finite floats are emitted via repr(), which the
    # loader's float pattern does not accept, so they come back as strings.
    assert _format_yaml_scalar(float("nan")) == "nan"
    assert _format_yaml_scalar(float("inf")) == "inf"
    assert _format_yaml_scalar(float("-inf")) == "-inf"
    assert _parse_yaml_scalar("nan") == "nan"
    assert _parse_yaml_scalar("inf") == "inf"


def test_saved_yaml_is_lf_only(tmp_path):
    path = save_pipeline({"a": "x\ny", "b": [1, 2]}, tmp_path / "lf.yaml")
    assert b"\r" not in path.read_bytes()


def test_pipeline_module_imports_without_pyside6():
    # Other tests in the session may have loaded Qt, so check in a fresh interpreter.
    code = "import sys, pyfiji.ext.pipeline; sys.exit(1 if 'PySide6' in sys.modules else 0)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
