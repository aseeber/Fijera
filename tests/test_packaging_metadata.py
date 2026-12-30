"""Zero-Qt PEP 561 and pyproject.toml packaging metadata checks."""
from __future__ import annotations

import pathlib

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

PY_TYPED_MARKERS = (
    "src/fijera/py.typed",
    "src/pyfiji/py.typed",
    "src/ij/py.typed",
)

EXPECTED_SDIST_EXCLUDES = {
    "docs/wayfinder/**/*.png",
    "paper",
    "scripts",
    ".codex",
    "AGENTS.md",
    "hel1.tif",
    "smFRETAnalyzer-1.0.0-SNAPSHOT.jar",
    "build",
    ".scratch",
}


def _load_pyproject() -> dict:
    return tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_pep561_py_typed_markers_exist_and_are_empty() -> None:
    for rel_path in PY_TYPED_MARKERS:
        marker = REPO_ROOT / rel_path
        assert marker.is_file(), f"missing PEP 561 marker: {rel_path}"
        assert marker.read_bytes() == b"", f"PEP 561 marker must be empty: {rel_path}"
        assert marker.read_text(encoding="utf-8") == "", f"expected empty UTF-8: {rel_path}"


def test_wheel_and_scripts_metadata() -> None:
    data = _load_pyproject()
    scripts = data["project"]["scripts"]
    assert scripts["fijera"] == "fijera.__main__:main"
    assert scripts["pyfiji"] == "pyfiji.__main__:main"

    wheel = data["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert wheel["packages"] == ["src/fijera", "src/pyfiji", "src/ij"]
    assert wheel["force-include"] == {
        "licenses": "pyfiji/licenses",
        "CITATION.cff": "pyfiji/CITATION.cff",
    }

    for pkg in wheel["packages"]:
        assert (REPO_ROOT / pkg / "py.typed").is_file(), f"missing py.typed in {pkg}"


def test_sdist_uses_exclude_for_lean_archive() -> None:
    data = _load_pyproject()
    sdist = data["tool"]["hatch"]["build"]["targets"]["sdist"]
    assert "include" not in sdist, "sdist must use exclude rather than overriding include"
    exclude = sdist["exclude"]
    assert isinstance(exclude, list)
    assert EXPECTED_SDIST_EXCLUDES.issubset(set(exclude))
    assert len(exclude) == len(set(exclude)), "duplicate entries in sdist.exclude"


def test_project_classifiers_authors_and_pytest_minversion() -> None:
    data = _load_pyproject()
    project = data["project"]
    assert project.get("authors") == [{"name": "A. Seeber"}]
    keywords = project.get("keywords")
    assert isinstance(keywords, list) and {"ImageJ", "Fiji", "microscopy"} <= set(keywords)

    assert project.get("license") == "LicenseRef-MITNC-1.0"
    assert project.get("license-files") == ["LICENSE"]
    classifiers = project.get("classifiers")
    assert isinstance(classifiers, list) and classifiers
    assert len(classifiers) == len(set(classifiers)), "duplicate entries in project.classifiers"
    assert "License :: OSI Approved :: MIT License" not in classifiers
    assert "Development Status :: 3 - Alpha" in classifiers
    assert "Development Status :: 4 - Beta" not in classifiers
    assert {
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.12",
    }.issubset(set(classifiers))

    extras = project.get("optional-dependencies", {})
    assert all(isinstance(v, list) and v for v in extras.values()), "empty optional-dependency extra"
    assert "docs" in extras and any("mkdocs-material" in dep for dep in extras["docs"])
    urls = project.get("urls", {})
    assert urls.get("Documentation") == "https://aseeber.github.io/Fijera/"

    pytest_cfg = data["tool"]["pytest"]["ini_options"]
    assert pytest_cfg.get("minversion") == "7.0"
