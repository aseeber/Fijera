"""Zero-Qt release packaging, CITATION.cff bundling, PEP 639 plugins, and doc tests (Wave 1C)."""
from __future__ import annotations

import importlib.util
import pathlib
import zipfile

import pytest

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from pyfiji import __main__ as cli
from pyfiji.ext import plugin_scaffold, reproducibility

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_script(rel: str):
    path = REPO_ROOT / rel
    spec = importlib.util.spec_from_file_location(f"_w1c_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pyproject_classifiers_and_citation_wheel_include() -> None:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    classifiers = set(data["project"]["classifiers"])
    for py_ver in ("3.10", "3.11", "3.12", "3.13"):
        assert f"Programming Language :: Python :: {py_ver}" in classifiers
    force_include = data["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    assert force_include.get("CITATION.cff") == "pyfiji/CITATION.cff"

    spec_text = (REPO_ROOT / "packaging" / "fijera.spec").read_text(encoding="utf-8")
    assert '("../CITATION.cff", "pyfiji")' in spec_text


def test_find_citation_cff_discovers_bundled_wheel_path(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_pkg = tmp_path / "site-packages" / "pyfiji"
    fake_ext = fake_pkg / "ext"
    fake_ext.mkdir(parents=True)
    bundled_cff = fake_pkg / "CITATION.cff"
    bundled_cff.write_text(
        'cff-version: 1.2.0\ntitle: "Fijera"\nversion: "0.7.0"\n'
        'authors:\n  - family-names: "Seeber"\n    given-names: "Andrew"\n',
        encoding="utf-8",
    )
    fake_repro = fake_ext / "reproducibility.py"
    fake_repro.write_text("", encoding="utf-8")

    empty_cwd = tmp_path / "isolated_cwd"
    empty_cwd.mkdir()
    monkeypatch.chdir(empty_cwd)
    monkeypatch.setattr(reproducibility, "__file__", str(fake_repro))

    found = reproducibility._find_citation_cff()
    assert found == bundled_cff
    parsed = reproducibility._parse_citation_cff()
    assert parsed is not None
    assert parsed["title"] == "Fijera"
    assert parsed["version"] == "0.7.0"


def test_verify_wheel_and_bundle_require_citation_cff(tmp_path: pathlib.Path) -> None:
    bo = _load_script("packaging/build_onefolder.py")
    assert "pyfiji/CITATION.cff" in bo.REQUIRED_WHEEL_ENTRIES

    whl = tmp_path / "no_cff.whl"
    with zipfile.ZipFile(whl, "w") as zf:
        for entry in bo.REQUIRED_WHEEL_ENTRIES:
            if entry != "pyfiji/CITATION.cff":
                zf.writestr(entry, "x\n")
        zf.writestr(
            "fijera-0.7.0.dist-info/METADATA",
            "Metadata-Version: 2.3\nName: fijera\nVersion: 0.7.0\n"
            "Provides-Extra: codecs\nRequires-Dist: imagecodecs>=2024.12.30; extra == 'codecs'\n",
        )
        zf.writestr(
            "fijera-0.7.0.dist-info/entry_points.txt",
            "[console_scripts]\nfijera = fijera.__main__:main\npyfiji = pyfiji.__main__:main\n"
            "[napari.manifest]\nfijera = pyfiji.ext:napari.yaml\n",
        )
        zf.writestr("fijera-0.7.0.dist-info/licenses/LICENSE", "MIT\n")

    errs = bo.verify_wheel(whl, expected_version="0.7.0")
    assert errs == ["wheel missing required entry: pyfiji/CITATION.cff"]


def test_release_check_crosschecks_citation_and_conda_versions(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rc = _load_script("packaging/release_check.py")
    errs, ver = rc.check_version_consistency()
    assert errs == []
    assert ver == "0.7.0"

    bad_cff = tmp_path / "CITATION.cff"
    bad_cff.write_text('cff-version: 1.2.0\nversion: "0.5.0"\n', encoding="utf-8")
    monkeypatch.setattr(rc, "CITATION_PATH", bad_cff)
    errs2, _ = rc.check_version_consistency()
    assert any("CITATION.cff='0.5.0'" in e for e in errs2), errs2


def test_all_example_plugins_use_pep639_setuptools_floor() -> None:
    plugin_tomls = sorted((REPO_ROOT / "examples" / "plugins").glob("*/pyproject.toml"))
    assert len(plugin_tomls) == 6
    for toml_path in plugin_tomls:
        data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
        reqs = data["build-system"]["requires"]
        assert any("setuptools>=77.0.3" in r for r in reqs), (toml_path, reqs)
        assert isinstance(data["project"]["license"], str)


def test_init_plugin_pep639_default_mit_and_cli_license_flag(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = plugin_scaffold.init_plugin("demo_mit", parent_dir=tmp_path)
    pyproj = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproj["build-system"]["requires"] == ["setuptools>=77.0.3"]
    assert pyproj["project"]["license"] == "MIT"
    assert pyproj["project"]["license-files"] == ["LICENSE"]
    lic_text = (root / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in lic_text and "Permission is hereby granted" in lic_text

    rc = cli.main(
        ["--init-plugin", "demo_apache", "--dir", str(tmp_path), "--license", "Apache-2.0"],
        prog="fijera",
        brand="Fijera",
    )
    assert rc == 0
    _ = capsys.readouterr()
    root_a = tmp_path / "demo_apache"
    pyproj_a = tomllib.loads((root_a / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproj_a["project"]["license"] == "Apache-2.0"
    assert "Apache-2.0" in (root_a / "LICENSE").read_text(encoding="utf-8")

    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--license", "MIT"], prog="fijera", brand="Fijera")
    assert exc_info.value.code == 2


def test_release_workflow_wires_lint_mypy_mkdocs_and_release_notes() -> None:
    text = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert '.[dev]' in text
    assert '.[docs]' in text
    assert "ruff check ." in text
    assert "mypy" in text
    assert "mkdocs build --strict" in text
    assert 'docs/releases/${TAG}.md' in text


def test_doc_contradictions_resolved() -> None:
    cli_ref = (REPO_ROOT / "docs" / "cli-reference.md").read_text(encoding="utf-8")
    assert "cannot be combined with `--batch` or `--pipeline`" not in cli_ref
    assert "--license SPDX" in cli_ref

    py_api = (REPO_ROOT / "docs" / "python-api.md").read_text(encoding="utf-8")
    assert "accepted only with `--batch-folder`" not in py_api
    assert "accepted with `--batch` or `--batch-folder`" in py_api

    scripting = (REPO_ROOT / "docs" / "scripting.md").read_text(encoding="utf-8")
    assert "`fijera --info`" in scripting

    conda_meta = (REPO_ROOT / "packaging" / "conda-recipe" / "meta.yaml").read_text(encoding="utf-8")
    assert "doc_url: https://aseeber.github.io/Fijera/" in conda_meta

    pkg_readme = (REPO_ROOT / "packaging" / "README.md").read_text(encoding="utf-8")
    assert "pyfiji/CITATION.cff" in pkg_readme
    assert "OME-NGFF v0.4 & v0.5" in pkg_readme
