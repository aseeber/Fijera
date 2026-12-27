"""NOT A TRANSCRIPTION — verify docs/api-reference.md covers every fijera.api export."""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
API_REF_PATH = ROOT / "docs" / "api-reference.md"
_HEADING_RE = re.compile(r"^### `([A-Za-z_][A-Za-z0-9_]*)`\s*$", re.MULTILINE)
_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _documented_symbols() -> list[str]:
    text = API_REF_PATH.read_text(encoding="utf-8")
    return _HEADING_RE.findall(text)


def test_api_reference_exists_and_uses_lf() -> None:
    assert API_REF_PATH.is_file(), f"missing {API_REF_PATH}"
    raw = API_REF_PATH.read_bytes()
    assert b"\r\n" not in raw, "docs/api-reference.md must use LF line endings"


def test_api_reference_covers_all_exports_without_stale_or_duplicates() -> None:
    from fijera import api

    live_exports = list(api.__all__)
    documented = _documented_symbols()

    assert len(live_exports) == len(set(live_exports)), "duplicate entries in fijera.api.__all__"
    assert len(documented) == len(set(documented)), (
        f"duplicate entries in docs/api-reference.md: "
        f"{sorted({s for s in documented if documented.count(s) > 1})}"
    )

    live_set = set(live_exports)
    doc_set = set(documented)
    missing = sorted(live_set - doc_set)
    stale = sorted(doc_set - live_set)
    assert not missing, f"fijera.api exports missing from docs/api-reference.md: {missing}"
    assert not stale, f"stale entries in docs/api-reference.md not in fijera.api.__all__: {stale}"


def test_api_reference_declares_live_count_and_no_qt_imported() -> None:
    from fijera import api

    text = API_REF_PATH.read_text(encoding="utf-8")
    assert f"**{len(api.__all__)}**" in text
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import fijera.api; "
            "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith(('PySide6.', 'shiboken6'))]; "
            "assert not qt, f'Unexpected Qt modules: {qt}'",
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_all_mkdocs_nav_pages_have_lf_and_valid_internal_links() -> None:
    """Every page declared in mkdocs.yml nav uses LF and has zero broken or excluded relative links."""
    docs_dir = ROOT / "docs"
    mkdocs_path = ROOT / "mkdocs.yml"
    raw_cfg = mkdocs_path.read_bytes()
    assert b"\r\n" not in raw_cfg, "mkdocs.yml must use LF line endings"
    cfg_text = raw_cfg.decode("utf-8")

    assert "site_url: https://aseeber.github.io/Fijera/" in cfg_text
    assert "edit_uri: edit/main/docs/" in cfg_text
    assert "logo: images/logo.svg" in cfg_text
    assert "favicon: images/logo.svg" in cfg_text
    for feat in ("content.action.edit", "content.action.view", "navigation.footer"):
        assert feat in cfg_text, f"mkdocs.yml missing Material feature {feat!r}"

    # Ensure bare `*.png` / `*.txt` exclusions no longer strip docs/images/*.png or docs/robots.txt
    excl_match = re.search(r"^exclude_docs:\s*\|\n((?:  .*\n)+)", cfg_text, re.M)
    assert excl_match is not None, "mkdocs.yml missing exclude_docs block"
    excl_lines = [ln.strip() for ln in excl_match.group(1).splitlines() if ln.strip()]
    assert "*.png" not in excl_lines, "bare *.png excludes docs/images/*.png"
    assert "*.txt" not in excl_lines, "bare *.txt excludes docs/robots.txt"
    assert (docs_dir / "robots.txt").is_file()
    assert (docs_dir / "images" / "cookbook-showcase.png").is_file()

    excluded_dirs = tuple(ln for ln in excl_lines if ln.endswith("/"))
    nav_pages = re.findall(r":\s+([A-Za-z0-9_./-]+\.md)\s*$", cfg_text, re.M)
    assert len(nav_pages) >= 18, f"expected full mkdocs nav, got {len(nav_pages)} pages"

    docs_resolved = docs_dir.resolve()
    for rel in nav_pages:
        page = docs_dir / rel
        assert page.is_file(), f"missing docs/{rel}"
        raw = page.read_bytes()
        assert b"\r\n" not in raw, f"docs/{rel} must use LF line endings"
        text = raw.decode("utf-8")
        for match in _LINK_RE.finditer(text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (page.parent / target).resolve()
            assert resolved.is_relative_to(docs_resolved), (
                f"docs/{rel} link escapes docs/: {target!r}"
            )
            rel_to_docs = resolved.relative_to(docs_resolved).as_posix()
            assert not any(rel_to_docs.startswith(prefix) for prefix in excluded_dirs), (
                f"docs/{rel} links into exclude_docs directory: {target!r} -> {rel_to_docs}"
            )
            assert resolved.exists(), f"docs/{rel} broken link: {target!r} -> {resolved}"


def test_docs_pages_workflow_enforces_strict_build_and_gates_deploy() -> None:
    """`.github/workflows/docs.yml` runs `mkdocs build --strict` and gates Pages deploy."""
    wf_path = ROOT / ".github" / "workflows" / "docs.yml"
    assert wf_path.is_file(), f"missing {wf_path}"
    raw = wf_path.read_bytes()
    assert b"\r\n" not in raw, ".github/workflows/docs.yml must use LF line endings"
    text = raw.decode("utf-8")
    assert "\t" not in text

    top_perms = re.search(r"^permissions:\n((?:  .*\n)+)", text, re.M)
    assert top_perms is not None
    assert "contents: read" in top_perms.group(1)
    assert "write" not in top_perms.group(1)

    assert "mkdocs build --strict" in text
    assert "site/robots.txt" in text
    assert "site/images/cookbook-showcase.png" in text
    assert "actions/configure-pages" in text
    assert "actions/upload-pages-artifact" in text
    assert "actions/deploy-pages" in text
    assert "vars.ENABLE_DOCS_DEPLOY == 'true'" in text
    assert "pages: write" in text
    assert "id-token: write" in text

    # `configure-pages` requires Pages API permission, so it must live in `deploy`, not `build`.
    build_blk, deploy_blk = text.split("\n  deploy:\n", 1)
    assert "actions/configure-pages" not in build_blk
    assert "actions/configure-pages" in deploy_blk
    assert "actions/deploy-pages" in deploy_blk

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        pass
    else:
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict) and {"build", "deploy"} <= set(parsed.get("jobs", {}))
