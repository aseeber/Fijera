"""Repository hygiene, SPEC 0 support policy, citation, license, and display-free import invariants."""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

import pytest

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"

REQUIRED_LICENSE_FILES = (
    "NOTICE.md",
    "LGPL-3.0.txt",
    "GPL-3.0.txt",
    "OFL-1.1.txt",
)

REQUIRED_PRE_COMMIT_HOOKS = {
    "https://github.com/pre-commit/pre-commit-hooks": {
        "check-yaml",
        "check-toml",
        "check-merge-conflict",
        "check-added-large-files",
    },
    "https://github.com/astral-sh/ruff-pre-commit": {
        "ruff-check",
    },
    "https://github.com/zizmorcore/zizmor-pre-commit": {
        "zizmor",
    },
}


def _read_lf_text(path: pathlib.Path) -> str:
    assert path.is_file(), f"missing required file: {path.relative_to(ROOT).as_posix()}"
    raw = path.read_bytes()
    assert b"\r\n" not in raw, f"{path.relative_to(ROOT).as_posix()} must use LF line endings"
    return raw.decode("utf-8")


def _parse_pre_commit_repos(text: str) -> dict[str, set[str]]:
    """Parse repo URLs and hook IDs from `.pre-commit-config.yaml` using stdlib only."""
    repos: dict[str, set[str]] = {}
    current_repo: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        repo_match = re.match(r"^-\s+repo:\s*(\S+)\s*$", stripped)
        if repo_match:
            current_repo = repo_match.group(1).strip("'\"")
            repos.setdefault(current_repo, set())
            continue
        id_match = re.match(r"^-\s+id:\s*(\S+)\s*$", stripped)
        if id_match:
            assert current_repo is not None, f"hook id {id_match.group(1)!r} appeared before repo"
            repos[current_repo].add(id_match.group(1).strip("'\""))
    return repos


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    src_str = str(SRC_DIR)
    existing = env.get("PYTHONPATH", "")
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


def test_ruff_toml_is_valid_and_matches_layer_a_conventions():
    """`ruff.toml` parses as valid TOML and enables Layer-A-compatible Ruff checks."""
    ruff_path = ROOT / "ruff.toml"
    text = _read_lf_text(ruff_path)
    data = tomllib.loads(text)

    assert data.get("target-version") == "py310"
    assert data.get("line-length") == 100

    exclude = set(data.get("extend-exclude", [])) | set(data.get("exclude", []))
    assert "docs/wayfinder" in exclude
    assert "build" in exclude

    lint = data.get("lint", {})
    assert isinstance(lint, dict)
    selected = set(lint.get("select", []))
    assert {"E", "F", "I", "UP", "B", "RUF"} <= selected

    ignored = set(lint.get("ignore", []))
    assert "E501" in ignored

    per_file = lint.get("per-file-ignores", {})
    assert "src/pyfiji/ij1/**/*.py" in per_file
    ij1_ignores = set(per_file["src/pyfiji/ij1/**/*.py"])
    assert {"E402", "E741"} <= ij1_ignores


def test_pre_commit_config_structure_hooks_and_excludes():
    """`.pre-commit-config.yaml` declares standard hooks, ruff-pre-commit, and excludes."""
    cfg_path = ROOT / ".pre-commit-config.yaml"
    text = _read_lf_text(cfg_path)
    assert "\t" not in text, ".pre-commit-config.yaml must not contain tab indentation"

    exclude_match = re.search(r"(?m)^exclude:\s*['\"]?([^'\"\r\n]+)['\"]?\s*$", text)
    assert exclude_match is not None, ".pre-commit-config.yaml missing top-level `exclude:`"
    exclude_regex = re.compile(exclude_match.group(1))
    assert exclude_regex.search("docs/wayfinder/index.md")
    assert exclude_regex.search("build/ij1src/ImageJ-1.54p/ij/IJ.java")
    assert not exclude_regex.search("src/pyfiji/api.py")

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        parsed_repos = _parse_pre_commit_repos(text)
    else:
        doc = yaml.safe_load(text)
        assert isinstance(doc, dict)
        assert isinstance(doc.get("repos"), list)
        parsed_repos = {
            entry["repo"]: {hook["id"] for hook in entry.get("hooks", [])}
            for entry in doc["repos"]
        }

    for repo_url, expected_hooks in REQUIRED_PRE_COMMIT_HOOKS.items():
        assert repo_url in parsed_repos, f"missing pre-commit repo: {repo_url}"
        missing = expected_hooks - parsed_repos[repo_url]
        assert not missing, f"{repo_url} missing hooks: {sorted(missing)}"


def test_citation_cff_has_required_1_2_0_fields():
    """`CITATION.cff` carries required CFF 1.2.0 metadata fields."""
    cff_path = ROOT / "CITATION.cff"
    text = _read_lf_text(cff_path)

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        assert re.search(r"(?m)^cff-version:\s*1\.2\.0\s*$", text)
        for key in ("message", "title", "type", "authors", "repository-code"):
            assert re.search(rf"(?m)^{re.escape(key)}:", text), f"CITATION.cff missing {key}"
        assert re.search(r"(?m)^license(?:-url)?:", text), "CITATION.cff missing license or license-url"
        assert re.search(r"(?m)^\s*-\s*family-names:\s*\S+", text)
        assert re.search(r"(?m)^\s*given-names:\s*\S+", text)
    else:
        data = yaml.safe_load(text)
        assert isinstance(data, dict)
        assert str(data.get("cff-version")) == "1.2.0"
        for key in ("message", "title", "type", "repository-code"):
            assert data.get(key), f"CITATION.cff missing {key}"
        assert data.get("license") or data.get("license-url"), (
            "CITATION.cff missing license or license-url"
        )
        authors = data.get("authors")
        assert isinstance(authors, list) and authors
        assert authors[0].get("family-names") and authors[0].get("given-names")


def test_all_four_license_files_present_under_licenses():
    """All four required notice/license files exist and are non-empty under `licenses/`."""
    top_license = ROOT / "LICENSE"
    assert top_license.is_file() and top_license.stat().st_size > 0

    licenses_dir = ROOT / "licenses"
    assert licenses_dir.is_dir()
    actual = {p.name for p in licenses_dir.iterdir() if p.is_file()}
    assert set(REQUIRED_LICENSE_FILES) <= actual, (
        f"missing license files: {sorted(set(REQUIRED_LICENSE_FILES) - actual)}"
    )
    for fname in REQUIRED_LICENSE_FILES:
        path = licenses_dir / fname
        assert path.stat().st_size > 0, f"licenses/{fname} is empty"


def test_python_support_doc_cites_spec0_and_matches_pyproject_and_support_links():
    """`docs/python-support.md` cites SPEC 0 and matches `pyproject.toml`; `SUPPORT.md` links both docs."""
    pyproject = tomllib.loads(_read_lf_text(ROOT / "pyproject.toml"))
    project = pyproject["project"]
    requires_python = project["requires-python"]
    numpy_deps = [d for d in project["dependencies"] if d.lower().startswith("numpy")]
    assert numpy_deps, "pyproject.toml missing numpy dependency"
    numpy_req = numpy_deps[0]

    support_doc = ROOT / "docs" / "python-support.md"
    doc_text = _read_lf_text(support_doc)
    assert "SPEC 0" in doc_text
    assert "3 years" in doc_text or "3-year" in doc_text
    assert "2 years" in doc_text or "2-year" in doc_text
    assert requires_python in doc_text, (
        f"docs/python-support.md missing requires-python {requires_python!r}"
    )
    numpy_floor = numpy_req.split("numpy", 1)[1]
    assert numpy_floor in doc_text, f"docs/python-support.md missing numpy floor {numpy_floor!r}"
    assert "packaging/release_check.py" in doc_text

    support_md = ROOT / "SUPPORT.md"
    support_text = _read_lf_text(support_md)
    assert "docs/python-support.md" in support_text
    assert "docs/validation.md" in support_text

    for md_path, md_text in ((support_doc, doc_text), (support_md, support_text)):
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", md_text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (md_path.parent / target).resolve()
            assert resolved.exists(), (
                f"{md_path.relative_to(ROOT).as_posix()} broken link: {target!r} -> {resolved}"
            )


@pytest.mark.parametrize("module_name", ["pyfiji.ij1", "pyfiji.ext", "pyfiji.api"])
def test_display_free_imports_never_import_pyside6(module_name: str):
    """Importing `pyfiji.ij1`, `pyfiji.ext`, and `pyfiji.api` in isolation loads zero `PySide6`."""
    probe = (
        "import importlib, sys\n"
        f"importlib.import_module({module_name!r})\n"
        "qt = sorted(m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.'))\n"
        "if qt:\n"
        "    print('unexpected PySide6 imports: ' + ', '.join(qt), file=sys.stderr)\n"
        "    raise SystemExit(2)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(ROOT),
        env=_subprocess_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, (
        f"importing {module_name} failed or pulled PySide6: "
        f"rc={proc.returncode}, stderr={proc.stderr!r}, stdout={proc.stdout!r}"
    )


def test_community_docs_and_issue_templates_use_lf_and_fijera_brand():
    """Governance docs and GitHub issue templates use LF endings, valid YAML, and Fijera branding."""
    for rel in (
        "CONTRIBUTING.md",
        "SECURITY.md",
        "SUPPORT.md",
        "CODE_OF_CONDUCT.md",
        "docs/python-support.md",
    ):
        text = _read_lf_text(ROOT / rel)
        assert "Fijera" in text, f"{rel} missing primary Fijera branding"

    templates_dir = ROOT / ".github" / "ISSUE_TEMPLATE"
    for name in ("bug_report.yml", "differs_from_fiji.yml", "feature_request.yml", "config.yml"):
        text = _read_lf_text(templates_dir / name)
        assert "\t" not in text, f"{name} contains tab indentation"
        if name in ("bug_report.yml", "differs_from_fiji.yml"):
            assert "Fijera" in text and "fijera --info --json" in text, (
                f"{name} missing Fijera branding / CLI command"
            )
        try:
            import yaml  # type: ignore[import-not-found]
        except ImportError:
            pass
        else:
            parsed = yaml.safe_load(text)
            assert isinstance(parsed, dict), f"{name} did not parse to a YAML mapping"


def test_citation_cff_has_release_metadata_and_pr_template_tracks_api_docs():
    """CITATION.cff carries version/date/docs URL, PR template tracks api-reference.md, and v0.6.0 notes use --info."""
    cff_text = _read_lf_text(ROOT / "CITATION.cff")
    assert 'version: "0.7.0"' in cff_text
    assert re.search(r'^date-released:\s*"?\d{4}-\d{2}-\d{2}"?\s*$', cff_text, re.MULTILINE)
    assert 'url: "https://aseeber.github.io/Fijera/"' in cff_text

    pr_template = _read_lf_text(ROOT / ".github" / "pull_request_template.md")
    assert "docs/api-reference.md" in pr_template

    for rel in ("docs/releases/v0.6.0.md", "docs/releases/v0.7.0.md"):
        notes = _read_lf_text(ROOT / rel)
        assert "fijera --info" in notes
        assert "fijera --doctor                        #" not in notes
        assert "check an environment with `fijera --doctor`" not in notes


def test_fijera_visual_assets_branding_and_dimensions():
    """Fijera branding visuals exist with valid dimensions, Fijera titles, and live doc links."""
    from PIL import Image

    logo_svg = _read_lf_text(ROOT / "docs" / "images" / "logo.svg")
    assert "<title id=\"title\">Fijera</title>" in logo_svg
    assert "PyFiji" not in logo_svg

    social = ROOT / "docs" / "images" / "social-preview.png"
    assert social.is_file()
    assert 0 < social.stat().st_size < 1_000_000
    with Image.open(social) as img:
        assert img.size == (1280, 640)

    old_toolbar = ROOT / "docs" / "images" / "toolbar-fiji-vs-pyfiji.png"
    new_toolbar = ROOT / "docs" / "images" / "toolbar-fiji-vs-fijera.png"
    assert not old_toolbar.exists()
    assert new_toolbar.is_file()
    with Image.open(new_toolbar) as img:
        assert img.size == (1851, 258)

    showcase = ROOT / "docs" / "images" / "cookbook-showcase.png"
    assert showcase.is_file()
    assert 0 < showcase.stat().st_size < 500_000
    with Image.open(showcase) as img:
        assert img.width >= 960 and img.height >= 260

    readme = _read_lf_text(ROOT / "README.md")
    assert "docs/images/toolbar-fiji-vs-fijera.png" in readme
    assert "toolbar-fiji-vs-pyfiji.png" not in readme
    assert "docs/images/cookbook-showcase.png" in readme

    cookbook = _read_lf_text(ROOT / "docs" / "cookbook.md")
    assert "images/cookbook-showcase.png" in cookbook
