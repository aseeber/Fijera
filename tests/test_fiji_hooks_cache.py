"""The per-jar stat-validated cache in `fiji_hooks.class_path` / `add_menu_items`.

Pure offline: synthetic jars under `tmp_path`, no Fiji install, no Qt.

The invariants: a cached scan answers exactly what an uncached one does; an unchanged jar is
not re-read; any change to a jar, or to the set of jars, is seen; and no caller can reach the
cached state through the `ClassPath` it is handed.
"""
from __future__ import annotations

import os
import zipfile

import pytest

from pyfiji import fiji_hooks

HOOKS = "net/imagej/legacy/DefaultLegacyHooks.class"
REFRESHER = "sc/fiji/compat/MenuRefresher.class"


@pytest.fixture(autouse=True)
def _fresh_cache():
    fiji_hooks.clear_caches()
    yield
    fiji_hooks.clear_caches()


def jar(path, entries):
    with zipfile.ZipFile(path, "w") as z:
        for name, text in entries.items():
            z.writestr(name, text)
    return str(path)


def snapshot(cp):
    return ([os.path.basename(p) for p in cp.config_jars],
            sorted(w for w in fiji_hooks.WANTED_CLASSES if cp.has(w)))


def uncached(home):
    fiji_hooks.clear_caches()
    cp = fiji_hooks.class_path(home)
    fiji_hooks.clear_caches()
    return cp


def build(tmp_path):
    (tmp_path / "jars").mkdir()
    (tmp_path / "plugins").mkdir()
    jar(tmp_path / "jars" / "hooks.jar", {HOOKS: "x", "plugins.config": 'Plugins, "A", a.A\n'})
    jar(tmp_path / "jars" / "nested.jar", {"nested/plugins.config": 'Plugins, "B", b.B\n'})
    jar(tmp_path / "plugins" / "refresher.jar", {REFRESHER: "y"})
    jar(tmp_path / "plugins" / "plain.jar", {"a/b.txt": "z"})
    (tmp_path / "plugins" / "corrupt.jar").write_bytes(b"not a zip at all")
    # A jar whose archive comment holds a fake EOCD signature: `_central_directory` returns
    # b"" and the zipfile fallback runs -- which, rfind-ing the same fake, cannot read it
    # either, so it is skipped identically cached or not (parity is the claim).
    with zipfile.ZipFile(tmp_path / "plugins" / "comment.jar", "w") as z:
        z.writestr("plugins.config", 'Plugins, "C", c.C\n')
        z.comment = b"PK\x05\x06" + b"\0" * 18
    return str(tmp_path)


def test_cached_and_uncached_scans_agree(tmp_path):
    home = build(tmp_path)
    expected = snapshot(uncached(home))
    assert expected == (["hooks.jar"], sorted([HOOKS, REFRESHER]))
    first = snapshot(fiji_hooks.class_path(home))   # fills the cache
    second = snapshot(fiji_hooks.class_path(home))  # served from it
    assert first == second == expected


def test_missing_home_and_missing_roots():
    assert snapshot(fiji_hooks.class_path(None)) == ([], [])


def test_missing_roots_dir(tmp_path):
    assert snapshot(fiji_hooks.class_path(str(tmp_path))) == ([], [])


def test_an_unchanged_jar_is_not_read_again(tmp_path, monkeypatch):
    home = build(tmp_path)
    fiji_hooks.class_path(home)
    calls = []
    real = fiji_hooks._central_directory
    monkeypatch.setattr(fiji_hooks, "_central_directory",
                        lambda p: calls.append(p) or real(p))
    fiji_hooks.class_path(home)
    # Only the corrupt jar (unreadable, so never cached) is re-read.
    assert [os.path.basename(p) for p in calls] == ["corrupt.jar"]


def test_a_changed_jar_is_reread(tmp_path):
    home = build(tmp_path)
    assert not fiji_hooks.class_path(home).has("fiji/util/Recent_Commands.class")
    jar(tmp_path / "plugins" / "plain.jar", {"fiji/util/Recent_Commands.class": "now"})
    assert fiji_hooks.class_path(home).has("fiji/util/Recent_Commands.class")


def test_a_new_mtime_alone_invalidates(tmp_path, monkeypatch):
    home = build(tmp_path)
    target = tmp_path / "plugins" / "plain.jar"
    fiji_hooks.class_path(home)
    st = target.stat()
    os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    calls = []
    real = fiji_hooks._central_directory
    monkeypatch.setattr(fiji_hooks, "_central_directory",
                        lambda p: calls.append(os.path.basename(p)) or real(p))
    fiji_hooks.class_path(home)
    assert "plain.jar" in calls


def test_added_and_deleted_jars_are_seen(tmp_path):
    home = build(tmp_path)
    fiji_hooks.class_path(home)                         # warm
    added = jar(tmp_path / "jars" / "zz_new.jar", {"plugins.config": 'Plugins, "N", n.N\n'})
    assert "zz_new.jar" in snapshot(fiji_hooks.class_path(home))[0]
    os.remove(added)
    assert "zz_new.jar" not in snapshot(fiji_hooks.class_path(home))[0]
    os.remove(tmp_path / "jars" / "hooks.jar")
    cp = fiji_hooks.class_path(home)
    assert not cp.has(HOOKS) and "hooks.jar" not in snapshot(cp)[0]


def test_returned_class_path_is_isolated_from_the_cache(tmp_path):
    home = build(tmp_path)
    cp = fiji_hooks.class_path(home)
    want = snapshot(cp)
    cp.config_jars.clear()
    cp._classes.clear()
    cp.config_jars.append("bogus.jar")
    cp._classes.add("bogus.class")
    again = fiji_hooks.class_path(home)
    assert again is not cp
    assert snapshot(again) == want
    assert not again.has("bogus.class")


def test_an_unreadable_jar_is_not_cached(tmp_path, monkeypatch):
    home = build(tmp_path)
    real = fiji_hooks._central_directory
    locked = {"on": True}

    def flaky(path):
        if locked["on"] and path.endswith("hooks.jar"):
            return None                                 # what an OSError becomes
        return real(path)

    monkeypatch.setattr(fiji_hooks, "_central_directory", flaky)
    assert not fiji_hooks.class_path(home).has(HOOKS)
    locked["on"] = False
    assert fiji_hooks.class_path(home).has(HOOKS)       # the transient failure was forgotten


def test_the_cache_is_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(fiji_hooks, "_JAR_CACHE_MAX", 3)
    (tmp_path / "jars").mkdir()
    for i in range(10):
        jar(tmp_path / "jars" / f"j{i}.jar", {"plugins.config": 'Plugins, "A", a.A\n'})
    cp = fiji_hooks.class_path(str(tmp_path))
    assert len(cp.config_jars) == 10
    assert len(fiji_hooks._jar_cache) <= 3


def test_wanted_classes_are_part_of_the_key(tmp_path, monkeypatch):
    home = build(tmp_path)
    assert fiji_hooks.class_path(home).has(HOOKS)
    monkeypatch.setattr(fiji_hooks, "WANTED_CLASSES", (REFRESHER,))
    cp = fiji_hooks.class_path(home)
    assert not cp.has(HOOKS) and cp.has(REFRESHER)


def test_config_text_is_cached_and_invalidated(tmp_path, monkeypatch):
    path = jar(tmp_path / "c.jar", {"plugins.config": "one\n"})
    reads = []
    real = zipfile.ZipFile

    class Spy(real):
        def read(self, *a, **k):
            reads.append(1)
            return super().read(*a, **k)

    monkeypatch.setattr(fiji_hooks.zipfile, "ZipFile", Spy)

    class Menus:
        def get_commands(self):
            return {}

    cp = fiji_hooks.ClassPath([path], {fiji_hooks.LEGACY_HOOKS_CLASS})
    fiji_hooks.add_menu_items(Menus(), cp)
    fiji_hooks.add_menu_items(Menus(), cp)
    assert len(reads) == 1
    jar(path, {"plugins.config": "a longer second text\n"})
    fiji_hooks.add_menu_items(Menus(), cp)
    assert len(reads) == 2
