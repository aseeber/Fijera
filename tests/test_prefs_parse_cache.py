"""`prefs.parse_properties` memoises per input text, and `_unescape` skips
backslash-free strings. Both must be invisible: same dict, same key order, same
errors as the original character-by-character reader, whose verbatim copy is the
oracle below. Pure offline, no Qt, safe under `--noconftest`.
"""
from __future__ import annotations

import random

import pytest

from pyfiji.ij1 import prefs

# ---------------------------------------------------------------------------
# The oracle: `parse_properties` / `_unescape` exactly as they were before the cache.
# ---------------------------------------------------------------------------

def _ref_ends_with_odd_backslash(s: str) -> bool:
    n = 0
    while n < len(s) and s[len(s) - 1 - n] == "\\":
        n += 1
    return n % 2 == 1


def _ref_unescape(s: str) -> str:
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c != "\\" or i + 1 >= len(s):
            out.append(c)
            i += 1
            continue
        n = s[i + 1]
        if n == "u":
            out.append(chr(int(s[i + 2:i + 6], 16)))
            i += 6
            continue
        out.append({"n": "\n", "t": "\t", "r": "\r", "f": "\f"}.get(n, n))
        i += 2
    return "".join(out)


def _ref_parse_properties(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip("\r")
        i += 1
        s = line.lstrip(" \t\f")
        if not s or s[0] in "#!":
            continue
        while _ref_ends_with_odd_backslash(s) and i < len(lines):
            s = s[:-1] + lines[i].rstrip("\r").lstrip(" \t\f")
            i += 1
        j, esc = 0, False
        while j < len(s):
            c = s[j]
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c in "=: \t\f":
                break
            j += 1
        key = _ref_unescape(s[:j])
        rest = s[j:].lstrip(" \t\f")
        if rest[:1] in ("=", ":"):
            rest = rest[1:].lstrip(" \t\f")
        out[key] = _ref_unescape(rest)
    return out


@pytest.fixture(autouse=True)
def _clean_cache():
    prefs._PARSE_PROPS_CACHE.clear()
    yield
    prefs._PARSE_PROPS_CACHE.clear()


def _corpus() -> list[str]:
    handwritten = [
        "",
        "\n",
        "   \n\t\n",
        "# comment\n! bang\na=1\n",
        "a=1\nb:2\nc 3\nd\t4\ne\f5\n",
        "a = 1\r\nb : 2\r\n",
        "a=1\na=2\na=3\n",
        "a=1\nb=2\na=3\n",
        "k=line one \\\n    continued\n",
        "k=even \\\\\nnext=1\n",
        "k=odd \\\\\\\n  cont\n",
        "k=trailing\\",
        "k=trailing\\\n",
        "k\\=eq=v\n",
        "k\\:colon:v\n",
        "k\\ space=v\n",
        "roicolor=\\#FFFF00\n",
        "path=C\\:\\\\Users\\\\x\n",
        "esc=a\\nb\\tc\\rd\\fe\n",
        "mu=\\u00b5m\n",
        "\\u00b5=key\n",
        "esc=\\#\\:\\=\\\\\n",
        "=novalue\n",
        ":novalue\n",
        "novalue\n",
        "key=\n",
        "  lead=ws\n",
        "k=v with trailing spaces   \n",
        "a=\\ leading-space-value\n",
        "a=1\n\n\n# c\n\nb=2",
        "\\",
        "k=\\x\\y\\z\n",
        prefs.VENDORED_PROPS.read_text(encoding="latin-1"),
    ]
    rng = random.Random(60_001)
    alphabet = ["a", "b", "k", "1", " ", "\t", "\f", "=", ":", "#", "!", "\\",
                "\\\\", "\\n", "\\t", "\\r", "\\f", "\\u00b5", "\\#", "\\:", "\n",
                "\r\n", "\n", "\n"]
    fuzzed: list[str] = []
    while len(fuzzed) < 120:
        t = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 60)))
        try:
            _ref_parse_properties(t)
        except ValueError:
            continue  # exercised separately; the corpus here is parseable inputs
        fuzzed.append(t)
    return handwritten + fuzzed


def test_parity_with_the_reference_parser_including_key_order():
    corpus = _corpus()
    assert len(corpus) >= 100
    for text in corpus:
        expected = _ref_parse_properties(text)
        for _ in range(2):  # first call fills the cache, second is served from it
            got = prefs.parse_properties(text)
            assert got == expected, repr(text)
            assert list(got) == list(expected), repr(text)


def test_unescape_parity_with_and_without_backslashes():
    for s in ["", "plain", "a b", "\\n", "x\\\\y", "\\u00b5", "trail\\", "\\#a"]:
        assert prefs._unescape(s) == _ref_unescape(s)


@pytest.mark.parametrize("trunc", ["k=\\u12", "\\u12=v", "k=ok\\u1"])
def test_truncated_unicode_escape_matches_the_reference(trunc):
    # `int("12", 16)` parses, so the original never raised here; parity is the claim.
    assert prefs.parse_properties(trunc) == _ref_parse_properties(trunc)
    assert prefs.parse_properties(trunc) == _ref_parse_properties(trunc)


@pytest.mark.parametrize("bad", ["k=\\uZZZZ", "\\uQQ12=v", "k=ok\\u12G4"])
def test_bad_unicode_escape_still_raises_and_is_not_cached(bad):
    with pytest.raises(ValueError):
        _ref_parse_properties(bad)
    for _ in range(2):
        with pytest.raises(ValueError):
            prefs.parse_properties(bad)
    assert bad not in prefs._PARSE_PROPS_CACHE


def test_mutating_the_returned_dict_never_leaks_into_later_calls():
    text = "a=1\nb=2\n"
    first = prefs.parse_properties(text)
    first["a"] = "mutated"
    first["new"] = "x"
    del first["b"]
    assert prefs.parse_properties(text) == {"a": "1", "b": "2"}
    second = prefs.parse_properties(text)  # a cache hit, too
    second.clear()
    assert prefs.parse_properties(text) == {"a": "1", "b": "2"}


def test_cache_is_bounded_and_evicts_oldest_but_keeps_a_touched_entry():
    hot = prefs.VENDORED_PROPS.read_text(encoding="latin-1")
    prefs.parse_properties(hot)
    for n in range(200):
        prefs.parse_properties(f"transient{n}=v\n")
        prefs.parse_properties(hot)  # touched on every round: never the oldest
        assert len(prefs._PARSE_PROPS_CACHE) <= 64
    assert hot in prefs._PARSE_PROPS_CACHE
    assert "transient0=v\n" not in prefs._PARSE_PROPS_CACHE
    assert "transient199=v\n" in prefs._PARSE_PROPS_CACHE


def test_untouched_oldest_entry_is_evicted_first_not_the_whole_cache():
    for n in range(64):
        prefs.parse_properties(f"k{n}=v\n")
    assert len(prefs._PARSE_PROPS_CACHE) == 64
    prefs.parse_properties("overflow=v\n")
    assert len(prefs._PARSE_PROPS_CACHE) == 64
    assert "k0=v\n" not in prefs._PARSE_PROPS_CACHE
    assert "k1=v\n" in prefs._PARSE_PROPS_CACHE


def test_load_props_sees_an_edited_loose_file_immediately(tmp_path):
    loose = tmp_path / prefs.PROPS_NAME
    try:
        prefs.set_home_dir(str(tmp_path))
        loose.write_text("marker.one=first\n", encoding="latin-1")
        assert prefs.load_props() == loose
        assert prefs._props == {"marker.one": "first"}
        loose.write_text("marker.two=second\n", encoding="latin-1")
        assert prefs.load_props() == loose
        assert prefs._props == {"marker.two": "second"}
        loose.unlink()
        assert prefs.load_props() == prefs.VENDORED_PROPS
        assert "marker.two" not in prefs._props
    finally:
        prefs.reset()
