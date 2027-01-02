"""Zero-Qt PEP 561 and pyproject.toml packaging metadata checks."""
from __future__ import annotations

import importlib.util
import io
import pathlib
import tarfile

import pytest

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
    "/docs/agents",
    "/prototypes",
    "/packages",
    "/paper",
    "/scripts",
    "/website",
    "/tests/test_website_staging.py",
    "/.agents",
    "/.codex",
    "/AGENTS.md",
    "/hel1.tif",
    "smFRETAnalyzer*.jar",
    "/build",
    "/.scratch",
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


def _load_sdist_verifier():
    spec = importlib.util.spec_from_file_location(
        "_test_sdist_verifier", REPO_ROOT / "packaging" / "build_onefolder.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.verify_sdist


def test_sdist_verifier_rejects_excluded_archive_members(tmp_path: pathlib.Path) -> None:
    excluded = [
        "build/ij1src/ij.jar", "packages/fijera-accel/pyproject.toml",
        "paper/paper.md", "prototypes/spike.py", "scripts/exec/py",
        "docs/agents/handover.md", "website/index.html",
        ".scratch/run.txt", ".codex/config.toml", ".agents/skills/verify/SKILL.md",
        "AGENTS.md", "hel1.tif",
        "plugins/smFRETAnalyzer-2.0.jar", "tests/test_website_staging.py",
    ]
    sdist = tmp_path / "fijera-test.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        for path in ["src/pyfiji/__init__.py", *excluded]:
            member = tarfile.TarInfo(f"fijera-test/{path}")
            member.size = 1
            archive.addfile(member, io.BytesIO(b"x"))

    verify_sdist = _load_sdist_verifier()
    assert verify_sdist(sdist) == [
        f"sdist contains excluded entry: fijera-test/{path}" for path in excluded
    ] + [
        f"sdist missing required entry: licenses/{name}"
        for name in ("GPL-3.0.txt", "LGPL-3.0.txt", "NOTICE.md", "OFL-1.1.txt", "PSF-2.0.txt", "FDLIBM.txt")
    ]
    sdist.write_bytes(b"invalid archive")
    assert "invalid sdist archive" in verify_sdist(sdist)[0]


def test_built_sdist_excludes_nested_projects_and_local_artifacts(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hatchling_build = pytest.importorskip("hatchling.build")
    monkeypatch.chdir(REPO_ROOT)
    sdist = tmp_path / hatchling_build.build_sdist(str(tmp_path))
    assert _load_sdist_verifier()(sdist) == []
    with tarfile.open(sdist, "r:gz") as archive:
        assert any(member.name.endswith("/src/pyfiji/__init__.py") for member in archive)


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
    assert urls.get("Homepage") == "https://fijera.com"
    assert urls.get("Repository") == "https://github.com/aseeber/Fijera"
    assert urls.get("Documentation") == "https://aseeber.github.io/Fijera/"

    pytest_cfg = data["tool"]["pytest"]["ini_options"]
    assert pytest_cfg.get("minversion") == "7.0"


def test_accel_urls_sdist_excludes_conda_licenses_and_notice_links() -> None:
    data = _load_pyproject()
    assert data["build-system"]["requires"] == ["hatchling>=1.27"]
    excludes = set(data["tool"]["hatch"]["build"]["targets"]["sdist"]["exclude"])
    assert {"/prototypes", "/docs/agents", "/website", "/packages", "/scripts", "/paper", "/build"} <= excludes

    accel_data = tomllib.loads(
        (REPO_ROOT / "packages" / "fijera-accel" / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert accel_data["project"]["urls"] == data["project"]["urls"]

    accel_readme = (REPO_ROOT / "packages" / "fijera-accel" / "README.md").read_text(
        encoding="utf-8"
    )
    assert "Once the release wheels are published" not in accel_readme

    conda_text = (REPO_ROOT / "packaging" / "conda-recipe" / "meta.yaml").read_text(
        encoding="utf-8"
    )
    assert "hatchling >=1.27" in conda_text
    assert "licenses/FDLIBM.txt" in conda_text
    assert "licenses/PSF-2.0.txt" in conda_text

    notice_text = (REPO_ROOT / "licenses" / "NOTICE.md").read_text(encoding="utf-8")
    assert "(../" not in notice_text
    assert "Both items remain open" not in notice_text
    assert "## Pre-publication review" not in notice_text

    release_yml = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    accel_job = release_yml.split("  publish-pypi-accel:", 1)[1]
    core_job = release_yml.split("  publish-pypi:", 1)[1].split("  publish-pypi-accel:", 1)[0]
    assert "skip-existing: true" in accel_job
    assert "skip-existing: true" not in core_job
