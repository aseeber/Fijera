"""`tools/scijava_index.index_jars`' stat-validated per-jar cache — pure offline.

Synthetic jars under `tmp_path` only. The cache must be invisible except in speed: the
directory is walked fresh, results are fresh lists, and an unreadable jar is never stored.
"""
from __future__ import annotations

import builtins
import json
import os
import pathlib
import sys
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import scijava_index as si


@pytest.fixture(autouse=True)
def fresh_cache():
    si._JAR_CACHE.clear()
    yield
    si._JAR_CACHE.clear()


def entry(klass, path):
    return {"class": klass, "values": {"menuPath": path}}


def write_jar(path, index=None, extra=b"x"):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Anything.class", extra)
        if index is not None:
            z.writestr(si.INDEX_KEY, "\n".join(json.dumps(e) for e in index))


def make_app(tmp_path):
    app = tmp_path / "app"
    (app / "jars").mkdir(parents=True)
    (app / "plugins").mkdir()
    write_jar(app / "jars" / "a.jar", [entry("a.A", "Plugins > A")])
    write_jar(app / "jars" / "b.jar", None)
    write_jar(app / "plugins" / "c.jar", [entry("c.C", "Plugins > C")])
    return app


def uncached(app):
    si._JAR_CACHE.clear()
    got = si.index_jars(str(app))
    si._JAR_CACHE.clear()
    return got


def opened(monkeypatch):
    """Record every path `index_jars` opens through the builtin."""
    seen = []
    real = builtins.open

    def spy(file, *a, **kw):
        seen.append(os.fspath(file))
        return real(file, *a, **kw)

    monkeypatch.setattr(builtins, "open", spy)
    return seen


def test_cached_output_equals_uncached_output(tmp_path):
    app = make_app(tmp_path)
    want = uncached(app)
    first = si.index_jars(str(app))
    second = si.index_jars(str(app))
    assert first == second == want
    assert [pathlib.Path(j).name for j, _ in want] == ["a.jar", "c.jar"]
    assert all(isinstance(j, pathlib.Path) and isinstance(r, str) for j, r in second)
    assert si.menu_paths(str(app)) == {"a.A": "Plugins > A", "c.C": "Plugins > C"}


def test_repeat_call_does_not_reopen_unchanged_jars(tmp_path, monkeypatch):
    app = make_app(tmp_path)
    si.index_jars(str(app))
    seen = opened(monkeypatch)
    si.index_jars(str(app))
    assert [p for p in seen if p.endswith(".jar")] == []


@pytest.mark.parametrize("how", ["size", "mtime"])
def test_modified_jar_is_reread(tmp_path, how):
    app = make_app(tmp_path)
    jar = app / "jars" / "a.jar"
    si.index_jars(str(app))
    if how == "size":
        write_jar(jar, [entry("a.A", "Plugins > Renamed Longer")])
    else:
        st = jar.stat()
        write_jar(jar, [entry("a.A", "Plugins > B")])           # same length as "Plugins > A"
        os.utime(jar, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    assert si.menu_paths(str(app))["a.A"] != "Plugins > A"


def test_added_and_removed_jars_are_always_reflected(tmp_path):
    app = make_app(tmp_path)
    si.index_jars(str(app))
    write_jar(app / "plugins" / "d.jar", [entry("d.D", "Plugins > D")])
    assert [pathlib.Path(j).name for j, _ in si.index_jars(str(app))] \
        == ["a.jar", "c.jar", "d.jar"]
    (app / "jars" / "a.jar").unlink()
    assert [pathlib.Path(j).name for j, _ in si.index_jars(str(app))] == ["c.jar", "d.jar"]


def test_unreadable_jar_is_reported_and_never_cached(tmp_path):
    app = make_app(tmp_path)
    bad = app / "plugins" / "bad.jar"
    bad.write_bytes(si.INDEX_KEY.encode() + b" but not a zip")
    want = uncached(app)
    assert (bad, None) in want
    first = si.index_jars(str(app))
    assert first == si.index_jars(str(app)) == want
    assert all(key[0] != os.fspath(bad) for key in si._JAR_CACHE)
    # Healed in place: the next call must see the real index, not a remembered failure.
    write_jar(bad, [entry("e.E", "Plugins > E")])
    assert si.menu_paths(str(app))["e.E"] == "Plugins > E"


def test_mutating_a_result_cannot_poison_the_cache(tmp_path):
    app = make_app(tmp_path)
    got = si.index_jars(str(app))
    got.clear()
    again = si.index_jars(str(app))
    again.append("junk")
    assert si.index_jars(str(app)) == uncached(app)
    declared = si.declarations(str(app))
    declared.clear()
    assert len(si.declarations(str(app))) == 2


def test_cache_is_bounded(tmp_path, monkeypatch):
    app = make_app(tmp_path)
    monkeypatch.setattr(si, "_CACHE_MAX", 2)
    si.index_jars(str(app))
    assert len(si._JAR_CACHE) <= 2
    assert si.index_jars(str(app)) == uncached(app)
