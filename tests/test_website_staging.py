"""Zero-Qt staging, grounding, link-integrity, and redaction checks for website/."""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from xml.etree import ElementTree

import pytest

import fijera
from fijera import api

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
WEBSITE_DIR = REPO_ROOT / "website"
DIST_DIR = WEBSITE_DIR / "dist"

REQUIRED_PAGES = (
    "index.html",
    "features.html",
    "cookbook.html",
    "migration.html",
    "validation.html",
    "404.html",
)

REQUIRED_IMAGES = (
    "logo.svg",
    "logo-wordmark-dark.svg",
    "logo-wordmark-light.svg",
    "social-preview.png",
    "cookbook-showcase.png",
    "toolbar-fiji-vs-fijera.png",
)

REQUIRED_AGENT_FILES = (
    "llms.txt",
    "llms-full.txt",
    "api-index.json",
    "index.md",
    "features.md",
    "cookbook.md",
    "migration.md",
    "validation.md",
)

CONTENT_PAGES = (
    ("index.html", "index.md"),
    ("features.html", "features.md"),
    ("cookbook.html", "cookbook.md"),
    ("migration.html", "migration.md"),
    ("validation.html", "validation.md"),
)

_LEGACY_BRAND_RE = re.compile("py" + "fiji", re.I)

USER_EXTRAS = ("gui", "formats", "lif-gpl", "codecs", "fast", "science", "all")

CANONICAL_ORIGIN = "https://fijera.com"

TEXT_SUFFIXES = frozenset(
    {".html", ".css", ".mjs", ".js", ".ts", ".json", ".svg", ".md", ".txt"}
)

# Assembled in halves so tools/redaction_sweep.py --check never self-hits.
_FORBIDDEN_NAME = "And" + "rew"
_FORBIDDEN_FOLDER = "Down" + "loads"
_FORBIDDEN_PATTERNS = (
    ("home directory", re.compile(r"[A-Za-z]:[\\/]Users[\\/]")),
    ("account name", re.compile(r"\b" + _FORBIDDEN_NAME + r"\b")),
    ("user folder", re.compile(r"\b" + _FORBIDDEN_FOLDER + r"\b")),
)


class _HtmlCollector(HTMLParser):
    """Collect static element IDs and asset/link attributes from an HTML document."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.refs: list[tuple[str, str, str, dict[str, str]]] = []
        self._in_style = False
        self.style_blocks: list[str] = []

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        elem_id = attr_map.get("id", "").strip()
        if elem_id:
            self.ids.add(elem_id)

        if tag_l == "style":
            self._in_style = True

        for key in ("href", "src"):
            if key in attr_map:
                self.refs.append((tag_l, key, attr_map[key], attr_map))

        if "srcset" in attr_map:
            for item in attr_map["srcset"].split(","):
                token = item.strip().split()[0] if item.strip() else ""
                if token:
                    self.refs.append((tag_l, "srcset", token, attr_map))

        for k, v in attr_map.items():
            if k.startswith("data-") and k.endswith("-src") and v.strip():
                self.refs.append((tag_l, k, v, attr_map))

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.style_blocks.append(data)


def _parse_citation_cff() -> dict[str, str]:
    text = (REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8")
    parsed: dict[str, str] = {}
    for key in (
        "title",
        "version",
        "date-released",
        "url",
        "repository-code",
        "family-names",
        "given-names",
    ):
        match = re.search(
            rf"^\s*(?:-\s+)?{re.escape(key)}:\s*\"?([^\"\n]+)\"?\s*$", text, re.M
        )
        assert match is not None, f"Missing {key!r} in CITATION.cff"
        parsed[key] = match.group(1).strip()
    return parsed


def _parse_pyproject_extras() -> set[str]:
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    section = re.search(
        r"^\[project\.optional-dependencies\]\s*\n([\s\S]*?)(?=^\[|\Z)",
        text,
        re.M,
    )
    assert section is not None, "Missing [project.optional-dependencies] in pyproject.toml"
    return set(re.findall(r"^([A-Za-z0-9_-]+)\s*=", section.group(1), re.M))


def _resolve_local_target(
    source_file: pathlib.Path, raw_ref: str, *, allow_fragment_only: bool
) -> tuple[pathlib.Path, str]:
    ref = raw_ref.strip()
    assert ref, f"{source_file.name}: empty reference"
    assert not ref.startswith("//"), f"{source_file.name}: protocol-relative ref {ref!r}"
    assert not re.match(r"^https?://", ref, re.I), (
        f"{source_file.name}: unexpected external URL {ref!r}"
    )
    assert not ref.startswith("/"), (
        f"{source_file.name}: non-portable root-relative ref {ref!r}"
    )

    parsed = urllib.parse.urlsplit(ref)
    if not parsed.path:
        assert allow_fragment_only, f"{source_file.name}: missing path in {ref!r}"
        return source_file, urllib.parse.unquote(parsed.fragment)

    target = (source_file.parent / parsed.path).resolve()
    dist_resolved = DIST_DIR.resolve()
    assert target.is_relative_to(dist_resolved), (
        f"{source_file.name}: path escapes website/dist/: {ref!r}"
    )
    if target.is_dir():
        target = target / "index.html"
    assert target.is_file(), f"{source_file.name}: broken ref {ref!r} -> {target}"
    return target, urllib.parse.unquote(parsed.fragment)


def test_existing_mkdocs_and_docs_preserved() -> None:
    """Existing MkDocs config, docs pages, and workflow remain intact alongside website/."""
    for rel in (
        "mkdocs.yml",
        "docs/index.md",
        "docs/api-reference.md",
        "docs/robots.txt",
        ".github/workflows/docs.yml",
    ):
        assert (REPO_ROOT / rel).is_file(), f"missing existing docs file: {rel}"


def test_website_dist_exists_with_no_node_modules() -> None:
    assert WEBSITE_DIR.is_dir(), "missing website/ directory"
    assert DIST_DIR.is_dir(), "missing website/dist/ directory"
    assert not list(WEBSITE_DIR.rglob("node_modules")), "node_modules/ is forbidden in website/"
    robots_dist = DIST_DIR / "robots.txt"
    assert robots_dist.is_file(), "missing website/dist/robots.txt"
    assert robots_dist.read_bytes() == (REPO_ROOT / "docs" / "robots.txt").read_bytes()


def test_sitemap_lists_canonical_pages_and_robots_references_it() -> None:
    sitemap = DIST_DIR / "sitemap.xml"
    assert sitemap.is_file(), "missing website/dist/sitemap.xml"
    root = ElementTree.fromstring(sitemap.read_bytes())
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    assert root.tag == f"{ns}urlset"
    locs = [node.text for node in root.findall(f"{ns}url/{ns}loc")]
    assert locs == [f"{CANONICAL_ORIGIN}/"] + [
        f"{CANONICAL_ORIGIN}/{html_name}" for html_name, _md in CONTENT_PAGES[1:]
    ]
    assert not any("404.html" in str(loc) for loc in locs)
    dates = [node.text for node in root.findall(f"{ns}url/{ns}lastmod")]
    assert len(dates) == len(locs)
    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d)) for d in dates)

    robots = (DIST_DIR / "robots.txt").read_text(encoding="utf-8")
    assert f"Sitemap: {CANONICAL_ORIGIN}/sitemap.xml" in robots.splitlines()


@pytest.mark.parametrize("page_name", REQUIRED_PAGES)
def test_required_dist_pages_present(page_name: str) -> None:
    page = DIST_DIR / page_name
    assert page.is_file(), f"missing website/dist/{page_name}"
    assert page.stat().st_size > 0


@pytest.mark.parametrize("image_name", REQUIRED_IMAGES)
def test_required_dist_images_match_docs_images(image_name: str) -> None:
    src_img = REPO_ROOT / "docs" / "images" / image_name
    dst_img = DIST_DIR / "assets" / "images" / image_name
    assert src_img.is_file(), f"missing source image docs/images/{image_name}"
    assert dst_img.is_file(), f"missing staged image website/dist/assets/images/{image_name}"
    assert dst_img.read_bytes() == src_img.read_bytes(), (
        f"website/dist/assets/images/{image_name} differs from docs/images/{image_name}"
    )


def test_grounding_parity_version_api_citation_and_extras_without_qt() -> None:
    """Verify live fijera.__version__, all api.__all__ exports, CITATION.cff, and extras."""
    qt_mods = [
        m
        for m in sys.modules
        if m == "PySide6" or m.startswith(("PySide6.", "shiboken6"))
    ]
    assert not qt_mods, f"Unexpected Qt modules imported: {qt_mods}"

    index_html = (DIST_DIR / "index.html").read_text(encoding="utf-8")
    features_html = (DIST_DIR / "features.html").read_text(encoding="utf-8")
    validation_html = (DIST_DIR / "validation.html").read_text(encoding="utf-8")

    version = fijera.__version__
    assert version in index_html
    assert version in features_html
    assert version in validation_html

    exports = list(api.__all__)
    assert len(exports) == 247, f"expected 247 live exports, got {len(exports)}"
    missing_symbols = [sym for sym in exports if sym not in features_html]
    assert not missing_symbols, f"API symbols missing from features.html: {missing_symbols[:10]}"

    entry_count = len(re.findall(r"\bdata-api-entry\b", features_html))
    section_count = len(re.findall(r"\bdata-api-section\b", features_html))
    assert entry_count == len(exports), (
        f"expected {len(exports)} [data-api-entry] hooks in features.html, got {entry_count}"
    )
    assert section_count == 24, (
        f"expected 24 [data-api-section] hooks in features.html, got {section_count}"
    )

    citation = _parse_citation_cff()
    year = citation["date-released"].split("-", 1)[0]
    for token in (
        citation["title"],
        citation["version"],
        citation["family-names"],
        citation["given-names"],
        year,
        citation["repository-code"],
    ):
        assert token in validation_html, (
            f"CITATION.cff field {token!r} missing from website/dist/validation.html"
        )

    pyproject_extras = _parse_pyproject_extras()
    assert set(USER_EXTRAS) <= pyproject_extras
    for extra in USER_EXTRAS:
        assert re.search(rf"\[[^\]]*\b{re.escape(extra)}\b[^\]]*\]", index_html), (
            f"pyproject extra {extra!r} missing from website/dist/index.html"
        )


def test_static_internal_links_anchors_and_zero_external_assets() -> None:
    """Every internal link, asset, CSS url(), and #fragment resolves without external CDNs."""
    html_files = sorted(DIST_DIR.rglob("*.html"))
    assert html_files, "no HTML files found in website/dist/"

    parsed_by_path: dict[pathlib.Path, _HtmlCollector] = {}
    for html_file in html_files:
        collector = _HtmlCollector()
        collector.feed(html_file.read_text(encoding="utf-8"))
        parsed_by_path[html_file.resolve()] = collector

    for html_file, collector in parsed_by_path.items():
        for tag, attr, val, attr_map in collector.refs:
            stripped = val.strip()
            if tag == "script" and attr == "src":
                _resolve_local_target(html_file, stripped, allow_fragment_only=False)
                continue
            if tag == "link" and attr == "href":
                rel_attr = attr_map.get("rel", "").lower()
                if any(
                    k in rel_attr
                    for k in ("stylesheet", "icon", "preload", "modulepreload", "manifest")
                ):
                    _resolve_local_target(html_file, stripped, allow_fragment_only=False)
                    continue
            if tag in {"img", "source"} or attr in {"src", "srcset"} or attr.startswith("data-"):
                _resolve_local_target(html_file, stripped, allow_fragment_only=False)
                continue

            if stripped.startswith("mailto:"):
                assert "@" in stripped, f"{html_file.name}: invalid mailto {stripped!r}"
                continue
            if re.match(r"^https?://", stripped, re.I):
                parsed_url = urllib.parse.urlsplit(stripped)
                assert parsed_url.scheme == "https" and parsed_url.netloc, (
                    f"{html_file.name}: external link must be valid https:// URL: {stripped!r}"
                )
                continue

            target, fragment = _resolve_local_target(
                html_file, stripped, allow_fragment_only=True
            )
            if fragment:
                target_collector = parsed_by_path.get(target.resolve())
                assert target_collector is not None, (
                    f"{html_file.name}: fragment #{fragment} targets non-HTML {target}"
                )
                assert fragment in target_collector.ids, (
                    f"{html_file.name}: missing fragment id {fragment!r} in {target.name}"
                )

        for css_text in collector.style_blocks:
            for match in re.finditer(r"url\(\s*([^)]+?)\s*\)", css_text):
                inner = match.group(1).strip().strip("\"'")
                _resolve_local_target(html_file, inner, allow_fragment_only=False)

    for css_file in sorted(DIST_DIR.rglob("*.css")):
        cleaned = re.sub(r"/\*[\s\S]*?\*/", "", css_file.read_text(encoding="utf-8"))
        for match in re.finditer(r"url\(\s*([^)]+?)\s*\)", cleaned):
            inner = match.group(1).strip().strip("\"'")
            _resolve_local_target(css_file.resolve(), inner, allow_fragment_only=False)


def test_website_total_size_well_under_one_mib() -> None:
    dist_bytes = sum(
        p.stat().st_size for p in DIST_DIR.rglob("*") if p.is_file()
    )
    total_bytes = sum(
        p.stat().st_size for p in WEBSITE_DIR.rglob("*") if p.is_file()
    )
    assert 0 < dist_bytes < 1_048_576, (
        f"website/dist/ size {dist_bytes} bytes exceeds 1 MiB budget"
    )
    assert 0 < total_bytes < 1_572_864, (
        f"website/ total size {total_bytes} bytes exceeds 1.5 MiB budget"
    )


def test_website_lf_endings_and_redaction_clean() -> None:
    text_files = [
        p
        for p in sorted(WEBSITE_DIR.rglob("*"))
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES
    ]
    text_files.append(pathlib.Path(__file__).resolve())
    assert len(text_files) > 5

    for path in text_files:
        raw = path.read_bytes()
        rel = path.relative_to(REPO_ROOT).as_posix()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in {rel}"
        assert b"\r" not in raw, f"Non-LF line ending in {rel}"
        text = raw.decode("utf-8")
        for lineno, line in enumerate(text.split("\n"), 1):
            for term, pattern in _FORBIDDEN_PATTERNS:
                assert not pattern.search(line), f"Redaction hit [{term}] in {rel}:{lineno}"
            for ch in line:
                cp = ord(ch)
                assert not (
                    (0xE0000 <= cp <= 0xE007F)
                    or cp in (0x200B, 0x200C, 0x200D, 0xFEFF)
                ), f"Hidden Unicode tag/zero-width U+{cp:04X} in {rel}:{lineno}"


def test_zero_legacy_brand_references_across_website() -> None:
    """No text or binary file under website/ may reference the legacy brand name."""
    all_files = [p for p in sorted(WEBSITE_DIR.rglob("*")) if p.is_file()]
    assert len(all_files) > 10
    hits: list[str] = []
    for path in all_files:
        rel = path.relative_to(REPO_ROOT).as_posix()
        raw_latin1 = path.read_bytes().decode("latin-1")
        if _LEGACY_BRAND_RE.search(raw_latin1):
            hits.append(rel)
    assert not hits, "Unexpected legacy brand references:\n" + "\n".join(hits[:20])


def test_agent_friendly_endpoints_and_parity() -> None:
    """Verify llms.txt, llms-full.txt, api-index.json, and Markdown mirrors match live API."""
    for name in REQUIRED_AGENT_FILES:
        target = DIST_DIR / name
        assert target.is_file(), f"missing website/dist/{name}"
        assert target.stat().st_size > 0, f"empty website/dist/{name}"

    llms_txt = (DIST_DIR / "llms.txt").read_text(encoding="utf-8")
    assert llms_txt.startswith("# Fijera\n")
    assert fijera.__version__ in llms_txt
    llms_links = re.findall(r"\[[^\]]+\]\((\./[^)]+)\)", llms_txt)
    assert len(llms_links) >= 7
    for rel_link in llms_links:
        resolved = (DIST_DIR / rel_link).resolve()
        assert resolved.is_relative_to(DIST_DIR.resolve())
        assert resolved.is_file(), f"broken link in llms.txt: {rel_link}"

    exports = list(api.__all__)
    features_md = (DIST_DIR / "features.md").read_text(encoding="utf-8")
    llms_full = (DIST_DIR / "llms-full.txt").read_text(encoding="utf-8")
    api_index = json.loads((DIST_DIR / "api-index.json").read_text(encoding="utf-8"))

    assert api_index["version"] == fijera.__version__
    assert api_index["api_count"] == len(exports)
    assert api_index["domain_count"] == 24
    indexed_names = []
    for dom in api_index["domains"]:
        for item in dom["exports"]:
            indexed_names.append(item["name"])
            assert item.get("sig") and item["name"] in item["sig"], (
                f"missing full signature in api-index.json for {item['name']}"
            )
    assert set(indexed_names) == set(exports)
    for sym in exports:
        assert sym in features_md, f"{sym} missing from features.md"
        assert sym in llms_full, f"{sym} missing from llms-full.txt"

    # Every Domain Index TOC anchor in features.md must match an actual ## heading slug
    md_heading_slugs = {
        re.sub(r"\s+", "-", re.sub(r"[^a-z0-9\s-]", "", m.group(1).lower()).strip())
        for m in re.finditer(r"^##\s+(.+)$", features_md, re.M)
    }
    toc_anchors = re.findall(r"^- \[[^\]]+\]\(#([^)]+)\)", features_md, re.M)
    assert len(toc_anchors) == 24, f"expected 24 TOC anchors in features.md, got {len(toc_anchors)}"
    for anchor in toc_anchors:
        assert anchor in md_heading_slugs, f"broken features.md TOC anchor #{anchor}"

    for _html_name, md_name in CONTENT_PAGES:
        md_text = (DIST_DIR / md_name).read_text(encoding="utf-8")
        assert md_text.startswith("---\n"), f"{md_name} missing YAML frontmatter"
        assert "> **For AI agents:**" in md_text, f"{md_name} missing top agent guidance note"
        assert "<nav" not in md_text and "<footer" not in md_text


def test_wcag_aa_contrast_tokens_dark_and_light() -> None:
    """Core UI foreground/background pairs in main.css pass WCAG AA (>= 4.5:1)."""
    css = (DIST_DIR / "styles" / "main.css").read_text(encoding="utf-8")
    root_block = re.search(r":root\s*\{([\s\S]*?)\}", css)
    light_block = re.search(r'\[data-theme="light"\]\s*\{([\s\S]*?)\}', css)
    assert root_block and light_block

    def extract_tokens(block: str) -> dict[str, str]:
        return {
            m.group(1): m.group(2).strip()
            for m in re.finditer(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", block)
        }

    dark = extract_tokens(root_block.group(1))
    light = {**dark, **extract_tokens(light_block.group(1))}

    def parse_rgb(val: str) -> tuple[float, float, float, float]:
        if val.startswith("#"):
            h = val.lstrip("#")
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
        m = re.match(r"rgba?\(([^)]+)\)", val)
        assert m, f"unparseable color: {val}"
        parts = [float(p.strip()) for p in m.group(1).split(",")]
        return (parts[0], parts[1], parts[2], parts[3] if len(parts) > 3 else 1.0)

    def composite(fg_rgba: tuple[float, float, float, float], bg_rgb: tuple[float, float, float]) -> tuple[float, float, float]:
        a = fg_rgba[3]
        return (
            fg_rgba[0] * a + bg_rgb[0] * (1.0 - a),
            fg_rgba[1] * a + bg_rgb[1] * (1.0 - a),
            fg_rgba[2] * a + bg_rgb[2] * (1.0 - a),
        )

    def rel_lum(rgb: tuple[float, float, float]) -> float:
        vals = []
        for c in rgb:
            s = c / 255.0
            vals.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

    def contrast(fg: tuple[float, float, float], bg: tuple[float, float, float]) -> float:
        l1, l2 = sorted((rel_lum(fg), rel_lum(bg)), reverse=True)
        return (l1 + 0.05) / (l2 + 0.05)

    for theme_name, tok in (("dark", dark), ("light", light)):
        bg_base = parse_rgb(tok["--bg-base"])[:3]
        bg_elev = parse_rgb(tok["--bg-elevated"])[:3]
        bg_panel = parse_rgb(tok["--bg-panel"])[:3]
        bg_code = parse_rgb(tok["--bg-code"])[:3]
        gold_soft_elev = composite(parse_rgb(tok["--accent-gold-soft"]), bg_elev)
        gold_soft_base = composite(parse_rgb(tok["--accent-gold-soft"]), bg_base)
        green_soft_panel = composite(parse_rgb(tok["--accent-green-soft"]), bg_panel)
        chip_panel = composite(parse_rgb(tok["--bg-chip"]), bg_panel)

        checks = [
            ("text-muted/bg-base", parse_rgb(tok["--text-muted"])[:3], bg_base),
            ("text-muted/bg-panel", parse_rgb(tok["--text-muted"])[:3], bg_panel),
            ("accent-gold/bg-panel", parse_rgb(tok["--accent-gold"])[:3], bg_panel),
            ("accent-gold/version-pill", parse_rgb(tok["--accent-gold"])[:3], gold_soft_elev),
            ("accent-gold/badge-gold", parse_rgb(tok["--accent-gold"])[:3], gold_soft_base),
            ("accent-green/badge-pass", parse_rgb(tok["--accent-green"])[:3], green_soft_panel),
            ("accent-blue-bright/badge", parse_rgb(tok["--accent-blue-bright"])[:3], chip_panel),
            ("white/accent-blue", (255.0, 255.0, 255.0), parse_rgb(tok["--accent-blue"])[:3]),
            ("skip-fg/accent-gold", parse_rgb(tok["--skip-fg"])[:3], parse_rgb(tok["--accent-gold"])[:3]),
            ("accent-gold-on-code/bg-code", parse_rgb(tok["--accent-gold-on-code"])[:3], bg_code),
        ]
        for label, fg, bg in checks:
            r = contrast(fg, bg)
            assert r >= 4.5, f"{theme_name} {label} contrast {r:.2f}:1 < 4.5:1 WCAG AA"


def test_json_ld_and_markdown_discovery_links() -> None:
    """Every HTML page exposes Schema.org JSON-LD, canonical origin, and Markdown links."""
    og_image_expected = f"{CANONICAL_ORIGIN}/assets/images/social-preview.png"
    for html_name, md_name in CONTENT_PAGES:
        html = (DIST_DIR / html_name).read_text(encoding="utf-8")
        expected_url = (
            f"{CANONICAL_ORIGIN}/"
            if html_name == "index.html"
            else f"{CANONICAL_ORIGIN}/{html_name}"
        )
        assert f'<link rel="canonical" href="{expected_url}">' in html
        assert f'<meta property="og:url" content="{expected_url}">' in html
        assert f'<meta property="og:image" content="{og_image_expected}">' in html
        assert f'rel="alternate" type="text/markdown" href="./{md_name}"' in html
        assert 'rel="describedby" type="text/markdown" href="./llms.txt"' in html
        ld_matches = re.findall(
            r'<script\s+type="application/ld\+json">([\s\S]*?)</script>', html
        )
        assert len(ld_matches) == 1, f"expected 1 JSON-LD block in {html_name}"
        parsed = json.loads(ld_matches[0])
        assert parsed["@context"] == "https://schema.org"
        graph = parsed.get("@graph", [])
        if html_name == "index.html":
            website_nodes = [n for n in graph if n.get("@type") == "WebSite"]
            app_nodes = [n for n in graph if n.get("@type") == "SoftwareApplication"]
            assert website_nodes and website_nodes[0].get("url") == f"{CANONICAL_ORIGIN}/"
            assert app_nodes and app_nodes[0].get("url") == f"{CANONICAL_ORIGIN}/"
        else:
            bc_nodes = [n for n in graph if n.get("@type") == "BreadcrumbList"]
            assert len(bc_nodes) == 1, f"expected BreadcrumbList in {html_name}"
            items = bc_nodes[0]["itemListElement"]
            assert items[0]["item"] == f"{CANONICAL_ORIGIN}/"
            assert items[1]["item"] == expected_url

    html_404 = (DIST_DIR / "404.html").read_text(encoding="utf-8")
    assert 'rel="canonical"' not in html_404
    assert 'property="og:url"' not in html_404
    assert f'<meta property="og:image" content="{og_image_expected}">' in html_404


def test_accel_macro_jit_lif_gpl_and_v070_counts() -> None:
    """Verify fijera-accel, Macro JIT, separate lif-gpl extra, and updated v0.7.0 counts."""
    index_html = (DIST_DIR / "index.html").read_text(encoding="utf-8")
    features_html = (DIST_DIR / "features.html").read_text(encoding="utf-8")
    migration_html = (DIST_DIR / "migration.html").read_text(encoding="utf-8")
    validation_html = (DIST_DIR / "validation.html").read_text(encoding="utf-8")
    llms_txt = (DIST_DIR / "llms.txt").read_text(encoding="utf-8")
    llms_full = (DIST_DIR / "llms-full.txt").read_text(encoding="utf-8")
    api_index = json.loads((DIST_DIR / "api-index.json").read_text(encoding="utf-8"))

    # 1. Dedicated fijera-accel install tab + Macro JIT coverage across pages and agent files
    for token in (
        "pip install fijera-accel",
        "0.2.0",
        "API_VERSION",
        "PEP 3118",
        "/fp:precise",
        "-ffp-contract=off -fno-fast-math",
        "FIJERA_NO_ACCEL=1",
        "FIJERA_NO_MACRO_JIT=1",
        "fijera --info --json",
    ):
        assert token in index_html, f"missing {token!r} in index.html"
        assert token in features_html, f"missing {token!r} in features.html"
        assert token in llms_full, f"missing {token!r} in llms-full.txt"

    assert "FIJERA_NO_ACCEL=1" in migration_html
    assert "FIJERA_NO_MACRO_JIT=1" in migration_html
    assert "285 / 285" in validation_html
    assert "test_fijera_accel.py" in validation_html
    assert "fijera-accel" in llms_txt
    assert "FIJERA_NO_MACRO_JIT=1" in llms_txt
    assert f"{CANONICAL_ORIGIN}/" in llms_txt

    assert api_index["site_url"] == CANONICAL_ORIGIN
    assert api_index["acceleration"]["package"] == "fijera-accel"
    assert api_index["acceleration"]["api_version"] == 2
    assert api_index["acceleration"]["parity_tests"] == "285 / 285"
    mode_ids = {m["id"]: m for m in api_index["install_modes"]}
    assert "accel" in mode_ids and mode_ids["accel"]["command"] == "pip install fijera-accel"
    assert "lif-gpl" in mode_ids and 'fijera[lif-gpl]' in mode_ids["lif-gpl"]["command"]

    # 2. Separate lif-gpl extra; [formats] and [all] do not bundle Leica .lif
    formats_panel = re.search(
        r'id="panel-install-formats"[\s\S]*?</div>\s*</div>', index_html
    )
    lif_panel = re.search(
        r'id="panel-install-lif-gpl"[\s\S]*?</div>\s*</div>', index_html
    )
    all_panel = re.search(
        r'id="panel-install-all"[\s\S]*?</div>\s*</div>', index_html
    )
    assert formats_panel and lif_panel and all_panel
    assert ".nd2 / .czi / .lif" not in formats_panel.group(0)
    assert "(.nd2, .czi, .lif" not in all_panel.group(0)
    assert "GPLv3" in lif_panel.group(0) and "readlif" in lif_panel.group(0)
    assert "fijera[lif-gpl]" in lif_panel.group(0)

    # 3. Updated v0.7.0 port-barrier and Tier-1 CI counts, with no stale figures in dist/
    for token in ("399", "291", "10,295", "420", "423", "424", "65"):
        assert token in index_html or token in validation_html, f"missing v0.7.0 count {token!r}"
    assert "60 / 10,295" in index_html
    assert "420" in validation_html and "65" in validation_html
    assert "399" in features_html and "291" in features_html and "10,295" in features_html
    assert "399" in migration_html and "291" in migration_html and "10,295" in migration_html

    for dist_file in sorted(DIST_DIR.rglob("*")):
        if not dist_file.is_file() or dist_file.suffix.lower() not in {".html", ".md", ".txt", ".json"}:
            continue
        text = dist_file.read_text(encoding="utf-8")
        rel = dist_file.relative_to(REPO_ROOT).as_posix()
        for stale in ("10,188", "Stage 33", "398 Layer-A", "398 modules", ".nd2 / .czi / .lif", "(.nd2, .czi, .lif"):
            assert stale not in text, f"stale v0.7.0 value {stale!r} still in {rel}"


def test_serve_markdown_content_negotiation_and_traversal_guard() -> None:
    """serve.mjs negotiates Accept: text/markdown with Vary: Accept and blocks traversal."""
    with subprocess.Popen(
        ["node", str(WEBSITE_DIR / "scripts" / "serve.mjs"), "--port", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as proc:
        try:
            assert proc.stdout is not None
            ready_line = proc.stdout.readline().strip()
            match = re.search(r"http://127\.0\.0\.1:(\d+)/", ready_line)
            assert match is not None, f"serve.mjs failed to start: {ready_line!r}"
            base = f"http://127.0.0.1:{match.group(1)}"

            # 1. Default HTML request receives HTML + Vary: Accept + Link + strict security headers
            req_html = urllib.request.Request(
                f"{base}/index.html",
                headers={"Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
            )
            with urllib.request.urlopen(req_html, timeout=5) as resp:
                assert resp.status == 200
                assert "text/html" in resp.headers.get("Content-Type", "")
                assert resp.headers.get("Vary") == "Accept"
                assert resp.headers.get("X-Content-Type-Options") == "nosniff"
                assert resp.headers.get("X-Frame-Options") == "DENY"
                assert resp.headers.get("Referrer-Policy") == "no-referrer"
                csp = resp.headers.get("Content-Security-Policy", "")
                assert "default-src 'self'" in csp and "unsafe-inline" not in csp
                link_hdr = resp.headers.get("Link", "")
                assert "./index.md" in link_hdr and "./llms.txt" in link_hdr
                assert b"<!DOCTYPE html>" in resp.read()

            # 2. Agent Accept: text/markdown request on root receives clean Markdown + X-Markdown-Tokens
            req_md = urllib.request.Request(
                f"{base}/",
                headers={"Accept": "text/markdown, text/html;q=0.5"},
            )
            with urllib.request.urlopen(req_md, timeout=5) as resp:
                assert resp.status == 200
                assert "text/markdown" in resp.headers.get("Content-Type", "")
                assert resp.headers.get("Vary") == "Accept"
                assert int(resp.headers.get("X-Markdown-Tokens", "0")) > 100
                assert "./index.html" in resp.headers.get("Link", "")
                body = resp.read().decode("utf-8")
                assert body.startswith("---\n")
                assert "# Fijera" in body

            # 3. Higher HTML q-value, q=0, and higher */* wildcard all stay HTML (RFC 9110)
            for accept_hdr in (
                "text/html;q=0.9, text/markdown;q=0.4",
                "text/markdown;q=0",
                "text/markdown;q=0.5, */*;q=0.9",
            ):
                req_prefer_html = urllib.request.Request(
                    f"{base}/features.html",
                    headers={"Accept": accept_hdr},
                )
                with urllib.request.urlopen(req_prefer_html, timeout=5) as resp:
                    assert resp.status == 200
                    assert "text/html" in resp.headers.get("Content-Type", ""), (
                        f"expected HTML for Accept: {accept_hdr}"
                    )

            # 4. Accept: text/markdown on 404.html and missing routes stays safe HTML
            req_404_page = urllib.request.Request(
                f"{base}/404.html", headers={"Accept": "text/markdown"}
            )
            with urllib.request.urlopen(req_404_page, timeout=5) as resp:
                assert resp.status == 200
                assert "text/html" in resp.headers.get("Content-Type", "")

            req_missing = urllib.request.Request(
                f"{base}/does-not-exist", headers={"Accept": "text/markdown"}
            )
            with pytest.raises(urllib.error.HTTPError) as miss_exc:
                urllib.request.urlopen(req_missing, timeout=5)
            assert miss_exc.value.code == 404
            miss_exc.value.close()

            req_head_missing = urllib.request.Request(
                f"{base}/does-not-exist", method="HEAD"
            )
            with pytest.raises(urllib.error.HTTPError) as head_exc:
                urllib.request.urlopen(req_head_missing, timeout=5)
            assert head_exc.value.code == 404
            assert head_exc.value.read() == b""
            head_exc.value.close()

            # 5. Direct /llms.txt and /api-index.json endpoints
            with urllib.request.urlopen(f"{base}/llms.txt", timeout=5) as resp:
                assert resp.status == 200
                assert int(resp.headers.get("X-Markdown-Tokens", "0")) > 100
                assert "# Fijera" in resp.read().decode("utf-8")

            with urllib.request.urlopen(f"{base}/api-index.json", timeout=5) as resp:
                assert resp.status == 200
                payload = json.loads(resp.read().decode("utf-8"))
                assert payload["api_count"] == len(api.__all__)

            # 6. Path traversal (including mixed dot-segment encoding) remains 403 Forbidden
            for traversal_path in ("/%2e%2e/pyproject.toml", "/%2e./pyproject.toml"):
                with pytest.raises(urllib.error.HTTPError) as exc_info:
                    urllib.request.urlopen(f"{base}{traversal_path}", timeout=5)
                assert exc_info.value.code == 403, f"expected 403 for {traversal_path}"
                exc_info.value.close()

            # 7. Missing Accept header stays HTML and HEAD negotiated Markdown has empty body
            with urllib.request.urlopen(f"{base}/index.html", timeout=5) as resp:
                assert resp.status == 200
                assert "text/html" in resp.headers.get("Content-Type", "")

            req_head_md = urllib.request.Request(
                f"{base}/",
                headers={"Accept": "text/markdown"},
                method="HEAD",
            )
            with urllib.request.urlopen(req_head_md, timeout=5) as resp:
                assert resp.status == 200
                assert "text/markdown" in resp.headers.get("Content-Type", "")
                assert resp.read() == b""
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


def test_anti_ai_language_hygiene() -> None:
    """Built site copy avoids em-dash crutches and bold-colon figcaption lead-ins."""
    em_dash_re = re.compile(r"\u2014|&mdash;|&#8212;|&#x2014;", re.I)
    figcaption_bold_colon_re = re.compile(
        r"<figcaption>\s*<strong>(?:(?!</strong>)[\s\S])*?:</strong>", re.I
    )
    prose_suffixes = frozenset({".html", ".md", ".txt", ".json"})

    for path in sorted(DIST_DIR.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in prose_suffixes:
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        assert not em_dash_re.search(text), f"Unexpected em dash in {rel}"
        if path.suffix.lower() == ".html":
            assert not figcaption_bold_colon_re.search(text), (
                f"Formulaic bold-colon figcaption lead-in in {rel}"
            )
