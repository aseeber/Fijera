"""`menus.get_configuration_file`'s per-jar cache: pure offline, synthetic jars in `tmp_path`.

The cache is keyed on `(path, mtime_ns, size)`, so the questions are: does a hit give the
answer an uncached read gives, does it skip reopening the jar, does a changed jar miss, and
is a jar that failed to open never remembered.
"""

import os
import zipfile

import pytest

from pyfiji.ij1 import menus


@pytest.fixture(autouse=True)
def _empty_cache(monkeypatch):
    monkeypatch.setattr(menus, "_JAR_CONFIG_CACHE", {})


def _jar(path, entries):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return str(path)


def _spy_opens(monkeypatch):
    opened = []
    real = zipfile.ZipFile

    def spy(*args, **kwargs):
        opened.append(args[0])
        return real(*args, **kwargs)

    monkeypatch.setattr(menus.zipfile, "ZipFile", spy)
    return opened


CONFIG = 'Plugins, "Hello", pkg.Hello_\n'


def _cases(tmp_path):
    corrupt = tmp_path / "corrupt.jar"
    corrupt.write_bytes(b"this is not a zip")
    return {
        "root": (_jar(tmp_path / "root.jar", {"plugins.config": CONFIG}), CONFIG),
        "nested": (_jar(tmp_path / "nested.jar", {"x.txt": "a", "foo/plugins.config": CONFIG}), CONFIG),
        "auto": (_jar(tmp_path / "auto.jar", {"My_Plugin.class": b"x"}),
                 'Plugins, "My Plugin", My_Plugin\n'),
        "none": (_jar(tmp_path / "none.jar", {"plain.class": b"x", "readme.txt": "r"}), None),
        "corrupt": (str(corrupt), None),
    }


def test_cached_answer_equals_uncached_answer(tmp_path):
    for label, (jar, expected) in _cases(tmp_path).items():
        first = menus.get_configuration_file(jar)
        second = menus.get_configuration_file(jar)
        assert first == expected, label
        assert second == expected, label


def test_a_hit_does_not_reopen_the_jar(tmp_path, monkeypatch):
    jar = _jar(tmp_path / "a.jar", {"plugins.config": CONFIG})
    none_jar = _jar(tmp_path / "b.jar", {"plain.class": b"x"})
    opened = _spy_opens(monkeypatch)
    for j in (jar, none_jar):
        menus.get_configuration_file(j)
    opens_after_first = len(opened)
    assert opens_after_first >= 2
    for j in (jar, none_jar):
        menus.get_configuration_file(j)
    assert len(opened) == opens_after_first


def test_a_size_change_invalidates(tmp_path):
    path = tmp_path / "a.jar"
    jar = _jar(path, {"plugins.config": CONFIG})
    assert menus.get_configuration_file(jar) == CONFIG
    st = os.stat(jar)
    other = 'Plugins, "Other", pkg.Other_\n# padding\n'
    _jar(path, {"plugins.config": other})
    os.utime(jar, ns=(st.st_atime_ns, st.st_mtime_ns))  # same mtime: only the size differs
    assert os.stat(jar).st_size != st.st_size
    assert menus.get_configuration_file(jar) == other


def test_an_mtime_change_invalidates(tmp_path, monkeypatch):
    jar = _jar(tmp_path / "a.jar", {"plugins.config": CONFIG})
    assert menus.get_configuration_file(jar) == CONFIG
    st = os.stat(jar)
    os.utime(jar, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    opened = _spy_opens(monkeypatch)
    assert menus.get_configuration_file(jar) == CONFIG
    assert opened, "a changed mtime must miss and reread the jar"


def test_a_corrupt_jar_is_never_cached_and_heals_in_place(tmp_path):
    path = tmp_path / "a.jar"
    path.write_bytes(b"not a zip at all")
    jar = str(path)
    assert menus.get_configuration_file(jar) is None
    assert menus._JAR_CONFIG_CACHE == {}
    _jar(path, {"plugins.config": CONFIG})
    assert menus.get_configuration_file(jar) == CONFIG


def test_a_missing_jar_is_not_cached(tmp_path):
    assert menus.get_configuration_file(str(tmp_path / "gone.jar")) is None
    assert menus._JAR_CONFIG_CACHE == {}


def test_the_cache_stays_bounded(tmp_path, monkeypatch):
    jar = _jar(tmp_path / "a.jar", {"plugins.config": CONFIG})
    filler = {("x", i, i): "t" for i in range(4096)}
    monkeypatch.setattr(menus, "_JAR_CONFIG_CACHE", filler)
    assert menus.get_configuration_file(jar) == CONFIG
    assert len(menus._JAR_CONFIG_CACHE) == 1
    assert menus.get_configuration_file(jar) == CONFIG
    assert len(menus._JAR_CONFIG_CACHE) == 1
