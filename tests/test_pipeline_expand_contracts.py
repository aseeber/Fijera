"""Contracts for pipeline ``${}`` expansion and binding lookup (offline, no Qt)."""

from __future__ import annotations

import subprocess
import sys

import pytest

from pyfiji.ext.pipeline import _expand_value, _lookup_binding


@pytest.mark.parametrize("val", [3, 2.5, [1, 2], (1, 2), {"a": 1}, None])
def test_whole_value_preserves_type(val):
    out = _expand_value("${v}", {"v": val}, {})
    assert out == val
    assert type(out) is type(val)


def test_partial_string_stringifies():
    assert _expand_value("prefix_${v}_suffix", {"v": None}, {}) == "prefix_None_suffix"
    assert _expand_value("a${v}b", {"v": 3}, {}) == "a3b"
    assert _expand_value("a${v}b", {"v": [1, 2]}, {}) == "a[1, 2]b"


def test_dotted_index_resolves_list_and_tuple():
    assert _expand_value("${x.0}", {"x": [10, 20]}, {}) == 10
    assert _expand_value("${x.1}", {"x": (10, 20)}, {}) == 20


def test_dotted_out_of_range_is_index_error():
    with pytest.raises(IndexError):
        _expand_value("${x.99}", {"x": [1]}, {})


def test_unresolved_token_is_value_error():
    with pytest.raises(ValueError, match="Unresolved reference"):
        _expand_value("${nope}", {}, {})
    with pytest.raises(ValueError):
        _lookup_binding("nope.deeper", {}, {})


class _Obj:
    title = "T"

    def __init__(self):
        self._secret = "s"


def test_private_and_dunder_attributes_do_not_resolve():
    b = {"obj": _Obj()}
    for tok in ("obj.__class__", "obj.__dict__", "obj._secret"):
        with pytest.raises(ValueError, match="Unresolved reference"):
            _expand_value("${" + tok + "}", b, {})


def test_public_attribute_and_underscore_mapping_key_still_resolve():
    assert _expand_value("${obj.title}", {"obj": _Obj()}, {}) == "T"
    assert _expand_value("${m._k}", {"m": {"_k": 5}}, {}) == 5


def test_variables_dotted_lookup_is_mapping_only():
    assert _expand_value("${vars.k}", {}, {"vars": {"k": 7}}) == 7
    with pytest.raises(ValueError):
        _expand_value("${vars.0}", {}, {"vars": [1, 2]})


def test_bare_identifier_only_in_inputs_and_not_path_keys():
    b = {"img": "IMG"}
    v = {"thr": 5}
    out = _expand_value({"image": "img", "level": "thr"}, b, v, in_inputs=True)
    assert out == {"image": "IMG", "level": 5}
    for key in ("path", "file", "output_path"):
        assert _expand_value({key: "img"}, b, v, in_inputs=True) == {key: "img"}
    assert _expand_value({"image": "img", "level": "thr"}, b, v, in_inputs=False) == {
        "image": "img",
        "level": "thr",
    }


def test_bare_identifier_unknown_stays_verbatim():
    assert _expand_value({"a": "zzz"}, {}, {}, in_inputs=True) == {"a": "zzz"}


def test_list_and_tuple_structure_preserved():
    out = _expand_value(["${a}", ("${a}", "x")], {"a": 1}, {})
    assert out == [1, (1, "x")]
    assert isinstance(out, list)
    assert isinstance(out[1], tuple)


def test_mapping_keys_coerced_to_str():
    out = _expand_value({1: "${a}", "k": {2: "z"}}, {"a": 9}, {})
    assert out == {"1": 9, "k": {"2": "z"}}


def test_no_pyside6_import():
    code = (
        "import sys; import pyfiji.ext.pipeline as p; "
        "p._expand_value('${v}', {'v': 1}, {}); "
        "sys.exit(1 if 'PySide6' in sys.modules else 0)"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0
