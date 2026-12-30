"""Repository hygiene, citation metadata, license, and support-doc invariants."""
from __future__ import annotations

import pathlib
import re

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent

REQUIRED_LICENSE_FILES = (
    "NOTICE.md",
    "LGPL-3.0.txt",
    "GPL-3.0.txt",
    "OFL-1.1.txt",
)


def _read_lf_text(path: pathlib.Path) -> str:
    assert path.is_file(), f"missing required file: {path.relative_to(ROOT).as_posix()}"
    raw = path.read_bytes()
    assert b"\r\n" not in raw, f"{path.relative_to(ROOT).as_posix()} must use LF line endings"
    return raw.decode("utf-8")


def test_pre_commit_config_is_valid_yaml():
    """`.pre-commit-config.yaml` uses LF endings, no tabs, and parses as valid YAML."""
    cfg_path = ROOT / ".pre-commit-config.yaml"
    text = _read_lf_text(cfg_path)
    assert "\t" not in text, ".pre-commit-config.yaml must not contain tab indentation"

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        assert re.search(r"(?m)^repos:\s*$", text)
    else:
        doc = yaml.safe_load(text)
        assert isinstance(doc, dict)
        assert isinstance(doc.get("repos"), list) and doc["repos"]


def test_citation_cff_has_required_1_2_0_fields():
    """`CITATION.cff` carries required CFF 1.2.0 metadata fields and matches pyproject version."""
    cff_path = ROOT / "CITATION.cff"
    text = _read_lf_text(cff_path)
    pyproject_ver = tomllib.loads(_read_lf_text(ROOT / "pyproject.toml"))["project"]["version"]

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        assert re.search(r"(?m)^cff-version:\s*1\.2\.0\s*$", text)
        for key in ("message", "title", "type", "authors", "repository-code", "version"):
            assert re.search(rf"(?m)^{re.escape(key)}:", text), f"CITATION.cff missing {key}"
        ver_match = re.search(r'(?m)^version:\s*["\']?([^"\'\r\n#]+?)["\']?\s*$', text)
        assert ver_match is not None and ver_match.group(1).strip() == pyproject_ver, (
            f"CITATION.cff version {ver_match.group(1).strip() if ver_match else None!r} "
            f"!= pyproject.toml {pyproject_ver!r}"
        )
        assert re.search(r"(?m)^license(?:-url)?:", text), "CITATION.cff missing license or license-url"
        assert re.search(r'(?m)^date-released:\s*"?\d{4}-\d{2}-\d{2}"?\s*$', text)
        assert re.search(r"(?m)^\s*-\s*family-names:\s*\S+", text)
        assert re.search(r"(?m)^\s*given-names:\s*\S+", text)
    else:
        data = yaml.safe_load(text)
        assert isinstance(data, dict)
        assert str(data.get("cff-version")) == "1.2.0"
        assert str(data.get("version")) == pyproject_ver
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("date-released", "")))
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


def test_python_support_doc_matches_pyproject_and_support_links():
    """`docs/python-support.md` matches `pyproject.toml` floors and relative links resolve."""
    pyproject = tomllib.loads(_read_lf_text(ROOT / "pyproject.toml"))
    project = pyproject["project"]
    requires_python = project["requires-python"]
    numpy_deps = [d for d in project["dependencies"] if d.lower().startswith("numpy")]
    assert numpy_deps, "pyproject.toml missing numpy dependency"
    numpy_req = numpy_deps[0]

    support_doc = ROOT / "docs" / "python-support.md"
    doc_text = _read_lf_text(support_doc)
    assert requires_python in doc_text, (
        f"docs/python-support.md missing requires-python {requires_python!r}"
    )
    numpy_floor = numpy_req.split("numpy", 1)[1]
    assert numpy_floor in doc_text, f"docs/python-support.md missing numpy floor {numpy_floor!r}"

    support_md = ROOT / "SUPPORT.md"
    support_text = _read_lf_text(support_md)

    for md_path, md_text in ((support_doc, doc_text), (support_md, support_text)):
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", md_text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (md_path.parent / target).resolve()
            assert resolved.exists(), (
                f"{md_path.relative_to(ROOT).as_posix()} broken link: {target!r} -> {resolved}"
            )


def test_issue_templates_use_lf_and_valid_yaml():
    """GitHub issue templates use LF endings, no tabs, and parse as YAML mappings."""
    templates_dir = ROOT / ".github" / "ISSUE_TEMPLATE"
    for name in ("bug_report.yml", "differs_from_fiji.yml", "feature_request.yml", "config.yml"):
        text = _read_lf_text(templates_dir / name)
        assert "\t" not in text, f"{name} contains tab indentation"
        try:
            import yaml  # type: ignore[import-not-found]
        except ImportError:
            pass
        else:
            parsed = yaml.safe_load(text)
            assert isinstance(parsed, dict), f"{name} did not parse to a YAML mapping"
