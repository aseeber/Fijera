// Tests for website/worker/index.js against the built website/dist/.
//
// Run from the repository root:
//   node website/scripts/build.mjs
//   node --test website/worker/worker.test.mjs
//
// env.ASSETS is mocked by reading files from website/dist/, the same files that
// Workers Static Assets would serve. No network, no Cloudflare account, no
// third-party packages.

import { test, describe, before } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import worker, { internals } from "./index.js";

const __filename = fileURLToPath(import.meta.url);
const WORKER_DIR = path.dirname(__filename);
const WEBSITE_DIR = path.resolve(WORKER_DIR, "..");
const DIST_DIR = path.join(WEBSITE_DIR, "dist");

const ORIGIN = "https://fijera.com";

const MOCK_TYPES = {
  ".html": "text/html",
  ".md": "text/markdown",
  ".css": "text/css",
  ".js": "text/javascript",
  ".json": "application/json",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".txt": "text/plain",
};

// Mimics the Workers Static Assets binding with html_handling "none" and
// not_found_handling "none": exact path match or a bare 404.
function createAssets(distDir) {
  const root = path.resolve(distDir);
  const calls = [];
  return {
    calls,
    async fetch(input, init) {
      const req = input instanceof Request ? input : new Request(input, init);
      const url = new URL(req.url);
      calls.push(url.pathname);
      let rel;
      try {
        rel = decodeURIComponent(url.pathname);
      } catch {
        return new Response("Bad Request", { status: 400 });
      }
      const file = path.resolve(root, `.${rel}`);
      if (!file.startsWith(root + path.sep)) {
        return new Response("Not Found", { status: 404 });
      }
      if (!fs.existsSync(file) || !fs.statSync(file).isFile()) {
        return new Response("Not Found", { status: 404 });
      }
      const data = fs.readFileSync(file);
      const etag = `"${createHash("sha1").update(data).digest("hex")}"`;
      if (req.headers.get("If-None-Match") === etag) {
        return new Response(null, { status: 304, headers: { ETag: etag } });
      }
      const ext = path.extname(file).toLowerCase();
      return new Response(req.method === "HEAD" ? null : data, {
        status: 200,
        headers: {
          "Content-Type": MOCK_TYPES[ext] || "application/octet-stream",
          "Content-Length": String(data.length),
          ETag: etag,
        },
      });
    },
  };
}

function distBytes(rel) {
  return fs.readFileSync(path.join(DIST_DIR, rel));
}

let env;

async function call(target, init = {}) {
  const url = target.startsWith("http") ? target : `${ORIGIN}${target}`;
  env.ASSETS.calls.length = 0;
  return worker.fetch(new Request(url, init), env, {});
}

function serveMjsCsp() {
  const src = fs.readFileSync(path.join(WEBSITE_DIR, "scripts", "serve.mjs"), "utf8");
  const m = src.match(/"Content-Security-Policy":\s*\n?\s*"([^"]+)"/);
  assert.ok(m, "could not find the CSP literal in website/scripts/serve.mjs");
  return m[1];
}

function assertSecurityHeaders(res, { https = true } = {}) {
  assert.equal(res.headers.get("X-Content-Type-Options"), "nosniff");
  assert.equal(res.headers.get("Referrer-Policy"), "no-referrer");
  assert.equal(res.headers.get("X-Frame-Options"), "DENY");
  const csp = res.headers.get("Content-Security-Policy");
  assert.ok(csp, "missing Content-Security-Policy");
  assert.equal(csp, serveMjsCsp(), "CSP must match website/scripts/serve.mjs");
  assert.ok(!/unsafe-inline|unsafe-eval/i.test(csp), "CSP must not allow unsafe-inline/unsafe-eval");
  for (const directive of [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
  ]) {
    assert.ok(csp.includes(directive), `CSP missing ${directive}`);
  }
  if (https) {
    assert.equal(res.headers.get("Strict-Transport-Security"), "max-age=31536000; includeSubDomains");
  } else {
    assert.equal(res.headers.get("Strict-Transport-Security"), null, "no HSTS over plain http");
  }
}

function assertHtmlLinks(res, mdName) {
  const link = res.headers.get("Link") || "";
  assert.ok(link.includes(`<./${mdName}>; rel="alternate"; type="text/markdown"`), `Link: ${link}`);
  assert.ok(link.includes(`<./llms.txt>; rel="describedby"; type="text/markdown"`), `Link: ${link}`);
  assert.ok(link.includes(`<./api-index.json>; rel="alternate"; type="application/json"`), `Link: ${link}`);
}

function assertMarkdownLinks(res, htmlName) {
  const link = res.headers.get("Link") || "";
  assert.ok(link.includes(`<./${htmlName}>; rel="alternate"; type="text/html"`), `Link: ${link}`);
  assert.ok(link.includes(`<./llms.txt>; rel="describedby"; type="text/markdown"`), `Link: ${link}`);
  assert.ok(link.includes(`<./api-index.json>; rel="alternate"; type="application/json"`), `Link: ${link}`);
}

before(() => {
  assert.ok(
    fs.existsSync(path.join(DIST_DIR, "index.html")),
    "website/dist/ is missing: run `node website/scripts/build.mjs` first"
  );
  env = { ASSETS: createAssets(DIST_DIR) };
});

describe("HTML pages and Markdown negotiation", () => {
  test("GET / serves index.html with Vary, Link, cache, and security headers", async () => {
    const res = await call("/");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Vary"), "Accept");
    assert.equal(res.headers.get("Cache-Control"), "public, max-age=300");
    assert.equal(res.headers.get("X-Markdown-Tokens"), null);
    assertHtmlLinks(res, "index.md");
    assertSecurityHeaders(res);
    const body = Buffer.from(await res.arrayBuffer());
    assert.ok(body.equals(distBytes("index.html")));
    assert.ok(body.toString("utf8").startsWith("<!DOCTYPE html>"));
  });

  test("GET / with Accept: text/markdown serves index.md", async () => {
    const res = await call("/", { headers: { Accept: "text/markdown" } });
    const expected = distBytes("index.md");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/markdown; charset=utf-8");
    assert.equal(res.headers.get("Vary"), "Accept");
    assert.equal(res.headers.get("X-Markdown-Tokens"), String(Math.ceil(expected.length / 4)));
    assert.ok(Number(res.headers.get("X-Markdown-Tokens")) > 100);
    assert.equal(res.headers.get("Cache-Control"), "public, max-age=300");
    assertMarkdownLinks(res, "index.html");
    assertSecurityHeaders(res);
    const body = Buffer.from(await res.arrayBuffer());
    assert.ok(body.equals(expected));
    assert.ok(body.toString("utf8").startsWith("---\n"));
    assert.ok(body.toString("utf8").includes("# Fijera"));
  });

  test("GET / with Accept: text/html, text/markdown;q=0.5 stays HTML", async () => {
    const res = await call("/", { headers: { Accept: "text/html, text/markdown;q=0.5" } });
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Vary"), "Accept");
    assertHtmlLinks(res, "index.md");
  });

  test("Accept edge cases follow RFC 9110 quality and specificity", async () => {
    const cases = [
      ["text/markdown, text/html;q=0.5", "text/markdown; charset=utf-8"],
      ["text/markdown;q=0.8, text/html;q=0.8", "text/markdown; charset=utf-8"],
      ["text/html;q=0.9, text/markdown;q=0.4", "text/html; charset=utf-8"],
      ["text/markdown;q=0", "text/html; charset=utf-8"],
      ["text/markdown;q=0.5, */*;q=0.9", "text/html; charset=utf-8"],
      ["text/markdown;q=0.5, text/*;q=0.9", "text/html; charset=utf-8"],
      ["text/markdown;q=0.9, */*;q=0.5", "text/markdown; charset=utf-8"],
      ["text/*", "text/html; charset=utf-8"],
      ["*/*", "text/html; charset=utf-8"],
      ["text/html,application/xhtml+xml,*/*;q=0.8", "text/html; charset=utf-8"],
    ];
    for (const [accept, type] of cases) {
      const res = await call("/features.html", { headers: { Accept: accept } });
      assert.equal(res.status, 200, accept);
      assert.equal(res.headers.get("Content-Type"), type, `Accept: ${accept}`);
      await res.arrayBuffer();
    }
  });

  test("GET /features.html serves HTML with a Link to features.md", async () => {
    const res = await call("/features.html");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Vary"), "Accept");
    assertHtmlLinks(res, "features.md");
    assertSecurityHeaders(res);
    assert.ok(Buffer.from(await res.arrayBuffer()).equals(distBytes("features.html")));
  });

  test("clean path /features maps to features.html and negotiates features.md", async () => {
    const html = await call("/features");
    assert.equal(html.status, 200);
    assert.equal(html.headers.get("Content-Type"), "text/html; charset=utf-8");
    assertHtmlLinks(html, "features.md");
    assert.ok(Buffer.from(await html.arrayBuffer()).equals(distBytes("features.html")));

    const md = await call("/features", { headers: { Accept: "text/markdown" } });
    assert.equal(md.status, 200);
    assert.equal(md.headers.get("Content-Type"), "text/markdown; charset=utf-8");
    assertMarkdownLinks(md, "features.html");
    assert.ok(Buffer.from(await md.arrayBuffer()).equals(distBytes("features.md")));
  });

  test("every content page negotiates its sibling mirror", async () => {
    for (const name of ["index", "features", "cookbook", "migration", "validation"]) {
      const res = await call(`/${name}.html`, { headers: { Accept: "text/markdown" } });
      assert.equal(res.status, 200, name);
      assert.equal(res.headers.get("Content-Type"), "text/markdown; charset=utf-8", name);
      assert.ok(Buffer.from(await res.arrayBuffer()).equals(distBytes(`${name}.md`)), name);
    }
  });

  test("GET /features.md serves Markdown with tokens and a Link back to HTML", async () => {
    const res = await call("/features.md");
    const expected = distBytes("features.md");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/markdown; charset=utf-8");
    assert.equal(res.headers.get("X-Markdown-Tokens"), String(Math.ceil(expected.length / 4)));
    assert.equal(res.headers.get("Vary"), null);
    assert.equal(res.headers.get("Cache-Control"), "public, max-age=300");
    assertMarkdownLinks(res, "features.html");
    assertSecurityHeaders(res);
    assert.ok(Buffer.from(await res.arrayBuffer()).equals(expected));
  });

  test("404.html requested directly stays HTML even when Markdown is preferred", async () => {
    const res = await call("/404.html", { headers: { Accept: "text/markdown" } });
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Vary"), null);
    assertSecurityHeaders(res);
    await res.arrayBuffer();
  });
});

describe("agent files and static assets", () => {
  for (const name of ["llms.txt", "llms-full.txt"]) {
    test(`GET /${name} adds X-Markdown-Tokens`, async () => {
      const res = await call(`/${name}`);
      const expected = distBytes(name);
      assert.equal(res.status, 200);
      assert.equal(res.headers.get("Content-Type"), "text/plain; charset=utf-8");
      assert.equal(res.headers.get("X-Markdown-Tokens"), String(Math.ceil(expected.length / 4)));
      assert.ok(Number(res.headers.get("X-Markdown-Tokens")) > 100);
      assert.equal(res.headers.get("Cache-Control"), "public, max-age=300");
      assertSecurityHeaders(res);
      const body = Buffer.from(await res.arrayBuffer());
      assert.ok(body.equals(expected));
      assert.ok(body.toString("utf8").startsWith("# Fijera"));
    });
  }

  test("GET /api-index.json serves JSON with a short cache", async () => {
    const res = await call("/api-index.json");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "application/json; charset=utf-8");
    assert.equal(res.headers.get("Cache-Control"), "public, max-age=300");
    assert.equal(res.headers.get("X-Markdown-Tokens"), null);
    assertSecurityHeaders(res);
    const payload = JSON.parse(await res.text());
    assert.equal(typeof payload.api_count, "number");
    assert.ok(Array.isArray(payload.domains));
  });

  test("GET /sitemap.xml lists the five canonical pages as XML", async () => {
    const res = await call("/sitemap.xml");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "application/xml; charset=utf-8");
    assert.equal(res.headers.get("X-Markdown-Tokens"), null);
    assertSecurityHeaders(res);
    const xml = await res.text();
    assert.ok(xml.startsWith('<?xml version="1.0" encoding="UTF-8"?>\n'));
    assert.ok(xml.includes('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'));
    assert.ok(xml.trimEnd().endsWith("</urlset>"));
    const locs = [...xml.matchAll(/<loc>([^<]*)<\/loc>/g)].map((m) => m[1]);
    assert.deepEqual(locs, [
      "https://fijera.com/",
      "https://fijera.com/features.html",
      "https://fijera.com/cookbook.html",
      "https://fijera.com/migration.html",
      "https://fijera.com/validation.html",
    ]);
    assert.equal([...xml.matchAll(/<lastmod>\d{4}-\d{2}-\d{2}<\/lastmod>/g)].length, 5);
    assert.ok(!xml.includes("404.html"));
  });

  test("GET /robots.txt has no Markdown token header", async () => {
    const res = await call("/robots.txt");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/plain; charset=utf-8");
    assert.equal(res.headers.get("X-Markdown-Tokens"), null);
    assert.ok(Buffer.from(await res.arrayBuffer()).equals(distBytes("robots.txt")));
  });

  test("CSS, JS, and images get a one-day cache and correct types", async () => {
    const cases = [
      ["/styles/main.css", "text/css; charset=utf-8"],
      ["/js/app.js", "application/javascript; charset=utf-8"],
      ["/assets/images/logo.svg", "image/svg+xml"],
      ["/assets/images/social-preview.png", "image/png"],
    ];
    for (const [p, type] of cases) {
      const res = await call(p);
      assert.equal(res.status, 200, p);
      assert.equal(res.headers.get("Content-Type"), type, p);
      assert.equal(res.headers.get("Cache-Control"), "public, max-age=86400", p);
      assertSecurityHeaders(res);
      assert.ok(Buffer.from(await res.arrayBuffer()).equals(distBytes(p.slice(1))), p);
    }
  });

  test("If-None-Match with a current ETag returns 304 with security headers", async () => {
    const first = await call("/styles/main.css");
    const etag = first.headers.get("ETag");
    assert.ok(etag, "asset ETag should pass through");
    await first.arrayBuffer();
    const res = await call("/styles/main.css", { headers: { "If-None-Match": etag } });
    assert.equal(res.status, 304);
    assert.equal(res.headers.get("ETag"), etag);
    assertSecurityHeaders(res);
    assert.equal((await res.arrayBuffer()).byteLength, 0);
  });
});

describe("canonical redirects", () => {
  const cases = [
    ["https://fijera.org/cookbook.html?a=1", "https://fijera.com/cookbook.html?a=1", true],
    ["https://www.fijera.com/", "https://fijera.com/", true],
    ["http://fijera.com/", "https://fijera.com/", false],
    ["http://fijera.com/features.md?x=1&y=2", "https://fijera.com/features.md?x=1&y=2", false],
    ["https://www.fijera.org/migration", "https://fijera.com/migration", true],
    ["http://www.fijera.org/", "https://fijera.com/", false],
    ["http://fijera.org/llms.txt", "https://fijera.com/llms.txt", false],
    ["https://WWW.FIJERA.COM/validation.html", "https://fijera.com/validation.html", true],
  ];
  for (const [from, to, https] of cases) {
    test(`${from} -> 301 ${to}`, async () => {
      const res = await call(from);
      assert.equal(res.status, 301);
      assert.equal(res.headers.get("Location"), to);
      assertSecurityHeaders(res, { https });
      assert.equal(env.ASSETS.calls.length, 0, "redirects must not touch ASSETS");
      assert.equal((await res.arrayBuffer()).byteLength, 0);
    });
  }

  test("HEAD on a non-canonical host also redirects", async () => {
    const res = await call("https://fijera.org/", { method: "HEAD" });
    assert.equal(res.status, 301);
    assert.equal(res.headers.get("Location"), "https://fijera.com/");
  });

  test("https://fijera.com/ itself is served, not redirected", async () => {
    const res = await call("https://fijera.com/");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Location"), null);
    await res.arrayBuffer();
  });

  test("workers.dev preview is served without a redirect loop", async () => {
    const res = await call("https://fijera-website.example.workers.dev/");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Location"), null);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assertSecurityHeaders(res, { https: true });
    assert.ok(Buffer.from(await res.arrayBuffer()).equals(distBytes("index.html")));

    const md = await call("https://fijera-website.example.workers.dev/cookbook", {
      headers: { Accept: "text/markdown" },
    });
    assert.equal(md.status, 200);
    assert.equal(md.headers.get("Content-Type"), "text/markdown; charset=utf-8");
    await md.arrayBuffer();
  });

  test("localhost and 127.0.0.1 over http are served without redirect or HSTS", async () => {
    for (const origin of ["http://localhost:8787", "http://127.0.0.1:8787"]) {
      const res = await call(`${origin}/features.html`);
      assert.equal(res.status, 200, origin);
      assert.equal(res.headers.get("Location"), null, origin);
      assertSecurityHeaders(res, { https: false });
      await res.arrayBuffer();
    }
  });
});

describe("errors, methods, and HEAD", () => {
  test("/missing returns the custom 404.html with root-relative links, status 404, and no-store", async () => {
    const res = await call("/missing");
    assert.equal(res.status, 404);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Cache-Control"), "no-store");
    assertSecurityHeaders(res);
    const expected = Buffer.from(
      distBytes("404.html").toString("utf8").replaceAll('="./', '="/'),
      "utf8",
    );
    const actual = Buffer.from(await res.arrayBuffer());
    assert.ok(actual.equals(expected));
    assert.equal(res.headers.get("Content-Length"), String(expected.byteLength));
    assert.ok(!actual.toString("utf8").includes('="./'));
    assert.ok(actual.toString("utf8").includes('href="/styles/main.css"'));
  });

  test("nested /docs/foo returns 404 with root-relative CSS, JS, and nav links", async () => {
    const res = await call("/docs/foo");
    assert.equal(res.status, 404);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Cache-Control"), "no-store");
    assertSecurityHeaders(res);
    const html = await res.text();
    assert.ok(!html.includes('="./'));
    assert.ok(html.includes('href="/styles/main.css"'));
    assert.ok(html.includes('src="/js/app.js"'));
    assert.ok(html.includes('href="/index.html"'));
  });

  test("protocol-relative //example.com/ path returns 404 instead of index.html", async () => {
    const res = await call("https://fijera.com//example.com/");
    assert.equal(res.status, 404);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Cache-Control"), "no-store");
    assertSecurityHeaders(res);
    await res.arrayBuffer();
  });

  test("missing paths with extensions and Markdown Accept still get the HTML 404", async () => {
    for (const p of ["/missing.html", "/missing.md", "/assets/nope.png", "/nested/dir/"]) {
      const res = await call(p, { headers: { Accept: "text/markdown" } });
      assert.equal(res.status, 404, p);
      assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8", p);
      assert.equal(res.headers.get("Cache-Control"), "no-store", p);
      assertSecurityHeaders(res);
      await res.arrayBuffer();
    }
  });

  test("HEAD /missing returns 404 with an empty body", async () => {
    const res = await call("/missing", { method: "HEAD" });
    assert.equal(res.status, 404);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assertSecurityHeaders(res);
    assert.equal((await res.arrayBuffer()).byteLength, 0);
  });

  test("POST / returns 405 with Allow, no-store, and security headers", async () => {
    const res = await call("/", { method: "POST", body: "x" });
    assert.equal(res.status, 405);
    assert.equal(res.headers.get("Allow"), "GET, HEAD");
    assert.equal(res.headers.get("Cache-Control"), "no-store");
    assertSecurityHeaders(res);
    assert.equal(await res.text(), "Method Not Allowed\n");
    assert.equal(env.ASSETS.calls.length, 0);
  });

  test("PUT, DELETE, PATCH, and OPTIONS also return 405, even on non-canonical hosts", async () => {
    for (const method of ["PUT", "DELETE", "PATCH", "OPTIONS"]) {
      const res = await call("http://fijera.org/", { method });
      assert.equal(res.status, 405, method);
      assert.equal(res.headers.get("Location"), null, method);
      assertSecurityHeaders(res, { https: false });
      await res.arrayBuffer();
    }
  });

  test("HEAD / returns headers with an empty body", async () => {
    const res = await call("/", { method: "HEAD" });
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
    assert.equal(res.headers.get("Content-Length"), String(distBytes("index.html").length));
    assert.equal(res.headers.get("Vary"), "Accept");
    assertHtmlLinks(res, "index.md");
    assertSecurityHeaders(res);
    assert.equal((await res.arrayBuffer()).byteLength, 0);
  });

  test("HEAD / with Accept: text/markdown returns Markdown headers and no body", async () => {
    const res = await call("/", { method: "HEAD", headers: { Accept: "text/markdown" } });
    const expected = distBytes("index.md");
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("Content-Type"), "text/markdown; charset=utf-8");
    assert.equal(res.headers.get("X-Markdown-Tokens"), String(Math.ceil(expected.length / 4)));
    assert.equal(res.headers.get("Content-Length"), String(expected.length));
    assert.equal((await res.arrayBuffer()).byteLength, 0);
  });

  test("traversal attempts and bad encodings are refused", async () => {
    for (const p of ["/..%5cpackage.json", "/%5c..%5cREADME.md", "/a%00b.html"]) {
      const res = await call(p);
      assert.equal(res.status, 403, p);
      assert.equal(res.headers.get("Cache-Control"), "no-store", p);
      assertSecurityHeaders(res);
      await res.arrayBuffer();
    }
    const bad = await call("/%E0%A4%A");
    assert.equal(bad.status, 400);
    assertSecurityHeaders(bad);
    await bad.arrayBuffer();
  });

  test("a throwing ASSETS binding yields a 500 that still carries security headers", async () => {
    const broken = { ASSETS: { fetch: async () => { throw new Error("boom"); } } };
    const res = await worker.fetch(new Request(`${ORIGIN}/`), broken, {});
    assert.equal(res.status, 500);
    assert.equal(res.headers.get("Cache-Control"), "no-store");
    assertSecurityHeaders(res);
  });
});

describe("helpers", () => {
  const { parseAcceptQuality, prefersMarkdown, canonicalRedirect, resolveAssetPath, cacheControlFor } = internals;

  test("parseAcceptQuality respects specificity and q-values", () => {
    assert.deepEqual(parseAcceptQuality(undefined, "text/markdown"), { q: -1, explicit: false });
    assert.deepEqual(parseAcceptQuality("text/markdown", "text/markdown"), { q: 1, explicit: true });
    assert.deepEqual(parseAcceptQuality("text/*;q=0.3, text/markdown;q=0.2", "text/markdown"), {
      q: 0.2,
      explicit: true,
    });
    assert.deepEqual(parseAcceptQuality("*/*;q=0.1", "text/html"), { q: 0.1, explicit: false });
    assert.deepEqual(parseAcceptQuality("application/json", "text/html"), { q: -1, explicit: false });
  });

  test("prefersMarkdown requires an explicit text/markdown with q > 0", () => {
    assert.equal(prefersMarkdown("text/markdown"), true);
    assert.equal(prefersMarkdown("text/markdown, text/html;q=0.5"), true);
    assert.equal(prefersMarkdown("text/html, text/markdown;q=0.5"), false);
    assert.equal(prefersMarkdown("text/markdown;q=0"), false);
    assert.equal(prefersMarkdown("*/*"), false);
    assert.equal(prefersMarkdown(""), false);
    assert.equal(prefersMarkdown(null), false);
  });

  test("canonicalRedirect only touches the owned hosts", () => {
    assert.equal(canonicalRedirect(new URL("https://fijera.com/x")), null);
    assert.equal(canonicalRedirect(new URL("http://fijera.com/x?q")), "https://fijera.com/x?q");
    assert.equal(canonicalRedirect(new URL("https://fijera.org/")), "https://fijera.com/");
    assert.equal(canonicalRedirect(new URL("https://www.fijera.org/a")), "https://fijera.com/a");
    assert.equal(canonicalRedirect(new URL("https://www.fijera.com/a")), "https://fijera.com/a");
    assert.equal(canonicalRedirect(new URL("http://localhost:8787/")), null);
    assert.equal(canonicalRedirect(new URL("http://127.0.0.1/")), null);
    assert.equal(canonicalRedirect(new URL("https://fijera-website.example.workers.dev/")), null);
    assert.equal(canonicalRedirect(new URL("https://fijera.com.evil.example/")), null);
  });

  test("resolveAssetPath maps directories and clean URLs", () => {
    assert.deepEqual(resolveAssetPath("/"), { status: 200, assetPath: "/index.html" });
    assert.deepEqual(resolveAssetPath("/docs/"), { status: 200, assetPath: "/docs/index.html" });
    assert.deepEqual(resolveAssetPath("/features"), { status: 200, assetPath: "/features.html" });
    assert.deepEqual(resolveAssetPath("/llms.txt"), { status: 200, assetPath: "/llms.txt" });
    assert.deepEqual(resolveAssetPath("/..%5cx"), { status: 403 });
    assert.deepEqual(resolveAssetPath("/%2e%2e/x"), { status: 403 });
    assert.deepEqual(resolveAssetPath("/%E0%A4%A"), { status: 400 });
  });

  test("cacheControlFor picks short, long, or no-store", () => {
    assert.equal(cacheControlFor("/index.html", 200), "public, max-age=300");
    assert.equal(cacheControlFor("/index.md", 200), "public, max-age=300");
    assert.equal(cacheControlFor("/api-index.json", 200), "public, max-age=300");
    assert.equal(cacheControlFor("/llms.txt", 200), "public, max-age=300");
    assert.equal(cacheControlFor("/styles/main.css", 200), "public, max-age=86400");
    assert.equal(cacheControlFor("/js/app.js", 200), "public, max-age=86400");
    assert.equal(cacheControlFor("/assets/images/logo.svg", 200), "public, max-age=86400");
    assert.equal(cacheControlFor("/index.html", 404), "no-store");
  });

  test("security headers mirror website/scripts/serve.mjs", () => {
    const src = fs.readFileSync(path.join(WEBSITE_DIR, "scripts", "serve.mjs"), "utf8");
    for (const [name, value] of Object.entries(internals.SECURITY_HEADERS)) {
      assert.ok(src.includes(`"${name}"`), `serve.mjs lacks ${name}`);
      if (name !== "Content-Security-Policy") {
        assert.ok(src.includes(`"${value}"`), `serve.mjs value differs for ${name}`);
      }
    }
    assert.equal(internals.SECURITY_HEADERS["Content-Security-Policy"], serveMjsCsp());
  });
});

describe("hygiene of the Worker files", () => {
  const owned = [
    path.join(WORKER_DIR, "index.js"),
    path.join(WORKER_DIR, "worker.test.mjs"),
    path.join(WEBSITE_DIR, "cloudflare.config.ts"),
    path.join(WEBSITE_DIR, "CLOUDFLARE-DEPLOY.md"),
  ];
  // Patterns are assembled from halves so this file never matches itself.
  const legacy = new RegExp("py" + "fiji", "i");
  const forbidden = [
    new RegExp("[A-Za-z]:[\\\\/]" + "Users[\\\\/]"),
    new RegExp("\\b" + "And" + "rew" + "\\b"),
    new RegExp("\\b" + "Down" + "loads" + "\\b"),
  ];

  test("owned files exist, are LF-only UTF-8 without BOM, and carry no legacy name", () => {
    for (const file of owned) {
      assert.ok(fs.existsSync(file), `missing ${path.basename(file)}`);
      const raw = fs.readFileSync(file);
      assert.ok(!(raw[0] === 0xef && raw[1] === 0xbb && raw[2] === 0xbf), `BOM in ${path.basename(file)}`);
      assert.ok(!raw.includes(0x0d), `CR in ${path.basename(file)}`);
      const text = new TextDecoder("utf-8", { fatal: true }).decode(raw);
      assert.ok(!legacy.test(text), `legacy name in ${path.basename(file)}`);
      for (const re of forbidden) {
        assert.ok(!re.test(text), `redaction hit ${re} in ${path.basename(file)}`);
      }
    }
  });

  test("no Wrangler configuration or node_modules under website/", () => {
    for (const name of ["wrangler.jsonc", "wrangler.json", "wrangler.toml"]) {
      assert.ok(!fs.existsSync(path.join(WEBSITE_DIR, name)), `${name} must not exist`);
    }
    assert.ok(!fs.existsSync(path.join(WEBSITE_DIR, "node_modules")), "node_modules must not exist");
  });

  test("index.js imports nothing", () => {
    const src = fs.readFileSync(path.join(WORKER_DIR, "index.js"), "utf8");
    assert.ok(!/^\s*import\s/m.test(src), "the Worker must stay dependency-free");
    assert.ok(!/\brequire\(/.test(src));
  });
});
