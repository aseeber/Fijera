# Fijera website: Cloudflare launch runbook

Staged locally. Nothing in this folder has been deployed, and no Cloudflare DNS, Worker, or Pages setting has been changed. Run the deploy steps below only after the repository owner says go.

| Item | Value |
| --- | --- |
| Canonical origin | `https://fijera.com` |
| Worker name | `fijera-website` |
| Account | `3b2898a5882a0c3a43e89cbdf9812c9a` |
| Zone `fijera.com` | `9881b7edad7ef55f251ba4c6add91822` |
| Zone `fijera.org` | `45dfa8062b60419107a4c6d453ed121d` |
| Worker code | `website/worker/index.js` (no dependencies) |
| Project config | `website/cloudflare.config.ts` (`cf` CLI format) |
| Static assets | `website/dist/` (built, gitignored) |
| Tests | `website/worker/worker.test.mjs` (`node:test`, mock `env.ASSETS` over `website/dist/`) |

What the Worker does on every request (it runs before the asset lookup):

- `GET` and `HEAD` only; anything else gets `405` with `Allow: GET, HEAD`.
- `http://` on any of the four hostnames, and `https://www.fijera.com`, `https://fijera.org`, `https://www.fijera.org`, get a `301` to `https://fijera.com<path><query>`. Other hosts (`localhost`, `127.0.0.1`, `*.workers.dev`) are served as they are, so previews never loop.
- The same security headers as `website/scripts/serve.mjs` (strict CSP with no `unsafe-inline`, `nosniff`, `no-referrer`, `X-Frame-Options: DENY`), plus `Strict-Transport-Security: max-age=31536000; includeSubDomains` on HTTPS.
- `/` maps to `/index.html`, `/features` to `/features.html`. HTML pages with a sibling `.md` get `Vary: Accept` and RFC 8288 `Link` headers; `Accept: text/markdown` (RFC 9110 q-values) returns the Markdown mirror with `X-Markdown-Tokens`. Direct `.md`, `llms.txt`, and `llms-full.txt` also carry `X-Markdown-Tokens`.
- Anything not in `dist/` returns `404.html` with status `404`.
- `Cache-Control`: `public, max-age=300` for HTML, Markdown, JSON, and text; `public, max-age=86400` for CSS, JS, and images; `no-store` for 4xx and 5xx.

## 1. Build and check locally

From the repository root:

```bash
node website/scripts/build.mjs
node website/scripts/link-check.mjs
node --test website/worker/worker.test.mjs
.venv/Scripts/python.exe -m pytest -q tests/test_website_staging.py
```

All four must pass before going further.

## 2. Install and sign in to `cf`

`cf` needs Node.js 22.18 or later. Check with `node --version` and upgrade first if needed.

```bash
npm install --global cf
cf --version
cf auth login
cf auth whoami
```

`cf auth whoami` must show the account above. `cf` does not reuse a Wrangler login.

## 3. Asset directory (decide before deploying)

`cloudflare.config.ts` has no asset-directory field (Cloudflare docs, "Programmatic configuration"). For a Worker that has both code and static assets, `cf` builds with the Wrangler bundler, which reads the directory from a separate `wrangler.config.ts` (experimental) and needs Wrangler 4.100 or later installed in the project. Neither file nor package is in this repository, on purpose. Pick one of these on launch day:

**Option A: `cf deploy` from a throwaway copy (recommended).** Copy `website/` (with a fresh `dist/`) to a scratch folder outside the repository, so that `node_modules/` never lands in `website/` (the link check and staging tests reject it). In the copy:

```bash
npm install --save-dev cf wrangler
```

Then add `wrangler.config.ts` next to `cloudflare.config.ts`:

```ts
import { defineWranglerConfig } from "wrangler/experimental-config";

export default defineWranglerConfig({
  assetsDirectory: "./dist",
});
```

Reference: <https://developers.cloudflare.com/cf/wrangler/migrate/> ("Build settings") and <https://developers.cloudflare.com/cf/wrangler/reference/> ("Build settings").

**Option B: Cloudflare API or Cloudflare MCP upload.** Upload `worker/index.js` and the files in `dist/` with the Workers Static Assets direct-upload flow: start an assets upload session, upload the missing file buckets, then upload the Worker module with the completion token. Use these values in the upload metadata: main module `index.js`, `compatibility_date` `2026-12-01`, an `assets` binding named `ASSETS`, and assets config `run_worker_first: true`, `not_found_handling: "none"`, `html_handling: "none"`. The Cloudflare MCP server's API tools can drive the same endpoints. Reference: <https://developers.cloudflare.com/workers/static-assets/direct-upload/>. Attach the custom domains afterwards (section 5).

## 4. Dry run, then deploy (Option A)

In the scratch copy:

```bash
cf deploy --dry-run
```

`--dry-run` builds and validates without sending any API request. Check that it reports the Worker `fijera-website`, entrypoint `./worker/index.js`, the `ASSETS` binding, the files from `dist/`, and the four domains. Then, with the owner's go-ahead:

```bash
cf deploy --message "Fijera website launch"
```

## 5. Custom domains

`worker.domains` in `cloudflare.config.ts` lists `fijera.com`, `www.fijera.com`, `fijera.org`, and `www.fijera.org`; `cf deploy` applies them and Cloudflare creates the DNS records and certificates. A hostname that already has an `A`, `AAAA`, or `CNAME` record (for example a parking record) blocks the attach.

Before deploying, list the records in both zones. Find the exact command with:

```bash
cf cli search "list DNS records in a zone"
```

and run it for zone `9881b7edad7ef55f251ba4c6add91822` and zone `45dfa8062b60419107a4c6d453ed121d`. Remove a conflicting record only with the owner's yes, and preview any `cf` delete with `--dry-run` first.

If a domain does not attach, add it in the dashboard: Workers and Pages, `fijera-website`, Settings, Domains and Routes, Add, Custom domain. Certificates can take a few minutes to issue.

## 6. Verify live

Use `curl` in Git Bash, or `curl.exe` in PowerShell.

```bash
# Canonical page: 200, text/html, CSP, HSTS, Vary: Accept, Link to ./index.md
curl -sSI https://fijera.com/

# Markdown negotiation: 200, text/markdown, X-Markdown-Tokens, Link to ./index.html
curl -sS -D - -o /dev/null -H "Accept: text/markdown" https://fijera.com/

# HTML stays preferred when it has the higher q-value
curl -sS -D - -o /dev/null -H "Accept: text/html, text/markdown;q=0.5" https://fijera.com/

# Clean URL and direct mirror
curl -sSI https://fijera.com/features
curl -sSI https://fijera.com/features.md

# Agent files: X-Markdown-Tokens on both llms files, JSON for the index
curl -sSI https://fijera.com/llms.txt
curl -sSI https://fijera.com/llms-full.txt
curl -sSI https://fijera.com/api-index.json

# Redirects: 301 with Location https://fijera.com/...
curl -sSI "https://fijera.org/cookbook.html?a=1"
curl -sSI https://www.fijera.org/
curl -sSI https://www.fijera.com/
curl -sSI http://fijera.com/

# Custom 404: status 404, Cache-Control: no-store, CSP present
curl -sSI https://fijera.com/missing

# Methods: 405 for POST
curl -sS -o /dev/null -w "%{http_code}\n" -X POST https://fijera.com/
```

If a zone has "Always Use HTTPS" turned on, `http://` requests are upgraded at the edge before the Worker runs, so `http://fijera.org/` may take two hops (`https://fijera.org/`, then `https://fijera.com/`). The final URL is the same.

## 7. Roll back

Roll back in the dashboard (Workers and Pages, `fijera-website`, Deployments) or find the command with `cf cli search "roll back a Worker deployment"`. To take the site off a hostname, remove that custom domain under Domains and Routes. Live logs: `npx wrangler tail fijera-website` (Wrangler is not added to the project for this).

## 8. After launch

- Confirm `[project.urls].Homepage` in `pyproject.toml` reads `https://fijera.com`.
- Tick the "Cloudflare Launch Checklist" in `website/README.md`.
- Set `workersDev: false` in `cloudflare.config.ts` and redeploy if the `workers.dev` preview should stop serving.
