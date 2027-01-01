# Fijera Website (Staged Locally)

Standalone zero-dependency static site for Fijera (`HTML5` + `CSS3` + `ES2022`, no `node_modules/`, no external CDN assets).

**Status:** Staged locally only. Do not publish, deploy, or change DNS until the repository owner explicitly asks to go live on Cloudflare under the Fijera domain.

## Commands

Run from the repository root:

```bash
node website/scripts/build.mjs          # Build website/dist/ (gitignored via dist/)
node website/scripts/serve.mjs --port 4173  # Local preview on http://127.0.0.1:4173/
node website/scripts/link-check.mjs     # Verify local links, anchors, LF, hygiene, JSON-LD, llms.txt
node website/scripts/browser-verify.mjs # Headless Chrome checks (Dark/Light, CSP, search, WebMCP)
```

Python staging and grounding tests (from the repo `.venv`):

```bash
.venv/Scripts/python.exe -m pytest -q tests/test_website_staging.py
```

## Sources & Build Outputs

`website/scripts/build.mjs` reads canonical repository files directly so the site stays in sync with releases:

- `pyproject.toml` (version)
- `CITATION.cff` (BibTeX and plain-text citations)
- `docs/api-reference.md` (all 24 domains and 247 `fijera.api` exports)
- `docs/images/` (all 6 logos and figures)
- `docs/robots.txt` (copied verbatim to `website/dist/robots.txt`)
- `website/src/data/site-data.json`, `website/src/partials/layout.html`, `website/src/pages/*.html`, `website/src/styles/main.css`, `website/src/js/app.js`

Generated files in `website/dist/`:

- HTML pages: `index.html`, `features.html`, `cookbook.html`, `migration.html`, `validation.html`, `404.html`
- Agent-ready files: `llms.txt`, `llms-full.txt`, `api-index.json` (full Python signatures), and sibling Markdown mirrors (`index.md`, `features.md`, `cookbook.md`, `migration.md`, `validation.md`)

## Invariants

- Keep `website/` free of legacy project-name references (checked in both text and binary files by `build.mjs`, `link-check.mjs`, and `tests/test_website_staging.py`).
- Keep `website/src/` and generated files LF-only (`\n`), plain human prose (no em-dash crutches or marketing filler), and WCAG AA compliant (`>= 4.5:1`) in both Dark and Light themes.
- Keep `mkdocs.yml`, `docs/`, and `.github/workflows/docs.yml` untouched alongside `website/`.

## Cloudflare Launch Checklist (When Ready)

1. Canonical origin `https://fijera.com` is wired in `website/src/data/site-data.json`, `<link rel="canonical">`, OpenGraph tags (`og:url`, `og:image`), `BreadcrumbList` JSON-LD `item` URLs, `llms.txt`, `api-index.json`, and sibling `.md` frontmatter. Keep `[project.urls].Homepage` aligned with `https://fijera.com`.
2. Rebuild `website/dist/` with `node website/scripts/build.mjs`, verify with `node website/scripts/link-check.mjs` and `pytest -q tests/test_website_staging.py`, then deploy via Cloudflare Workers Static Assets when the owner approves going live on `fijera.com` (with canonical redirects from `www.fijera.com`, `fijera.org`, and `www.fijera.org`). Mirror the local `serve.mjs` headers: strict zero-`unsafe-inline` `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, RFC 8288 `Link` headers, and RFC 9110 `Accept: text/markdown` negotiation (`Vary: Accept`, `X-Markdown-Tokens`).
