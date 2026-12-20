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


def test_new_mkdocs_pages_have_lf_and_valid_internal_links() -> None:
    docs_dir = ROOT / "docs"
    new_pages = (
        "index.md",
        "getting-started.md",
        "migrating-from-fiji.md",
        "cookbook.md",
        "cli-reference.md",
        "api-reference.md",
    )
    for name in new_pages:
        page = docs_dir / name
        assert page.is_file(), f"missing docs/{name}"
        raw = page.read_bytes()
        assert b"\r\n" not in raw, f"docs/{name} must use LF line endings"
        text = raw.decode("utf-8")
        for match in _LINK_RE.finditer(text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (page.parent / target).resolve()
            assert resolved.is_relative_to(docs_dir.resolve()), (
                f"docs/{name} link escapes docs/: {target!r}"
            )
            assert resolved.exists(), f"docs/{name} broken link: {target!r} -> {resolved}"
