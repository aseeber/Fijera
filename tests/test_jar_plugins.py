"""`tools/jar_plugins.py` offline: the parser's arms and the four `findings()` tags."""
import pathlib
import sys
import zipfile

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import jar_plugins as jp

CONFIG = (
    "# a comment\n"
    'Plugins>Foo, "Alpha", pkg.Alpha_\n'
    '"Beta", pkg.Beta_\n'
    'Plugins, "Gamma", pkg.Gamma_\n'
    'File>Import, "Delta", pkg.Delta_\n'
)

ROWS = [
    ("listing", "a_nocfg.jar", "", "", "", ""),
    ("listing", "b_empty.jar", "", "", "", ""),
    ("listing", "c_cfg.jar", "", "", "", ""),
    ("no-config", "a_nocfg.jar", "", "", "", ""),
    ("empty-config", "b_empty.jar", "", "", "", ""),
    ("entry", "c_cfg.jar", "1", "Plugins>Foo", "Alpha", "pkg.Alpha_"),
    ("entry", "c_cfg.jar", "2", "", "Beta", "pkg.Beta_"),
    ("entry", "c_cfg.jar", "2", "Plugins", "Gamma", "pkg.Gamma_"),
    ("entry", "c_cfg.jar", "3", "File>Import", "Delta", "pkg.Delta_"),
]


@pytest.fixture(autouse=True)
def _restore_statics():
    from pyfiji.ij1 import menus, prefs

    names = ("_imagej_path", "_plugins_path", "_macros_path", "_jar_files", "_macro_files")
    saved_menus = {n: getattr(menus, n) for n in names}
    saved_home = prefs._imagej_dir
    try:
        yield
    finally:
        for n, v in saved_menus.items():
            setattr(menus, n, v)
        prefs._imagej_dir = saved_home


def _jar(path, members):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)


@pytest.fixture
def install(tmp_path):
    plugins = tmp_path / "inst" / "plugins"
    plugins.mkdir(parents=True)
    _jar(plugins / "a_nocfg.jar", {"readme.txt": "x"})
    _jar(plugins / "b_empty.jar", {"plugins.config": "# only a comment\n"})
    _jar(plugins / "c_cfg.jar", {"plugins.config": CONFIG})
    return tmp_path / "inst"


def test_rows_cover_every_arm(install):
    assert jp.rows(str(install)) == ROWS


def test_render_is_header_plus_tab_rows(install):
    want = jp.HEADER + "".join("\t".join(r) + "\n" for r in ROWS)
    assert jp.render(str(install)) == want


def _matching(install, tmp_path):
    tsv = tmp_path / "listing.tsv"
    tsv.write_bytes(jp.render(str(install)).encode("utf-8"))
    return tsv


def test_findings_clean(install, tmp_path):
    assert jp.findings(install, target=_matching(install, tmp_path)) == []


def test_main_check_clean(install, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(jp, "TARGET", str(_matching(install, tmp_path)))
    assert jp.main(["--check", "--ijpath", str(install)]) == 0
    assert "the committed listing is" in capsys.readouterr().out


def test_missing_ijpath(tmp_path):
    assert [b.split(":")[0] for b in jp.findings(None, target=tmp_path / "x")] == ["missing-ijpath"]


def test_missing_dir(tmp_path):
    bad = jp.findings(tmp_path / "nope", target=tmp_path / "x")
    assert [b.split(":")[0] for b in bad] == ["missing-dir"]


def test_missing_target(install, tmp_path):
    bad = jp.findings(install, target=tmp_path / "absent.tsv")
    assert [b.split(":")[0] for b in bad] == ["missing-target"]


def test_mismatch_names_first_line(install, tmp_path):
    tsv = _matching(install, tmp_path)
    lines = tsv.read_text(encoding="utf-8").splitlines(keepends=True)
    lines[3] = "listing\tzzz_other.jar\t\t\t\t\n"
    tsv.write_bytes("".join(lines).encode("utf-8"))
    bad = jp.findings(install, target=tsv)
    assert len(bad) == 1 and bad[0].startswith("mismatch:")
    assert "line 4" in bad[0]


def test_bare_check_still_refuses():
    with pytest.raises(SystemExit) as exc:
        jp.main(["--check"])
    assert exc.value.code == 2
