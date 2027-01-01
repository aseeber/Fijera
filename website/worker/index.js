// Cloudflare Worker for the Fijera website (Workers Static Assets, env.ASSETS).
//
// Runs before every asset lookup (assets.runWorkerFirst = true) so that it can:
//   - send 301 redirects from http:// and the non-canonical hosts to https://fijera.com,
//   - refuse methods other than GET and HEAD with 405,
//   - add the same security headers as website/scripts/serve.mjs to every response,
//   - negotiate Accept: text/markdown (RFC 9110) against the sibling .md mirrors,
//     with Vary: Accept, RFC 8288 Link headers, and X-Markdown-Tokens,
//   - serve 404.html with status 404 for anything that is not a built asset.
//
// Pure ES module, no dependencies. Only the default export is a Worker handler;
// the named `internals` object exposes the helpers to worker.test.mjs.

const CANONICAL_HOST = "fijera.com";
const CANONICAL_ORIGIN = `https://${CANONICAL_HOST}`;

// Hosts this Worker owns. Any other host (localhost, 127.0.0.1, *.workers.dev
// previews) is served as-is, so local and preview runs never redirect.
const OWNED_HOSTS = new Set([
  "fijera.com",
  "www.fijera.com",
  "fijera.org",
  "www.fijera.org",
]);

const SECURITY_HEADERS = Object.freeze({
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY",
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
});

const HSTS_VALUE = "max-age=31536000; includeSubDomains";

const MIME_TYPES = Object.freeze({
  ".html": "text/html; charset=utf-8",
  ".md": "text/markdown; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".xml": "application/xml; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".txt": "text/plain; charset=utf-8",
});

const CACHE_SHORT = "public, max-age=300";
const CACHE_LONG = "public, max-age=86400";
const CACHE_NONE = "no-store";

const LONG_CACHE_EXTENSIONS = new Set([
  ".css",
  ".js",
  ".mjs",
  ".svg",
  ".png",
  ".jpg",
  ".jpeg",
  ".gif",
  ".webp",
  ".avif",
  ".ico",
  ".woff",
  ".woff2",
]);

const MARKDOWN_TOKEN_FILES = new Set(["llms.txt", "llms-full.txt"]);

const NOT_FOUND_PAGE = "/404.html";

// RFC 9110 section 12.5.1 quality lookup respecting media-range specificity
// (exact > type/* > */*). Same algorithm as website/scripts/serve.mjs.
function parseAcceptQuality(acceptHeader, targetType) {
  if (!acceptHeader || typeof acceptHeader !== "string") {
    return { q: -1, explicit: false };
  }
  const [targetMain] = targetType.toLowerCase().split("/");
  const targetWildcard = `${targetMain}/*`;

  let bestSpec = -1;
  let bestQ = -1;
  let hasExplicitTarget = false;

  for (const part of acceptHeader.split(",")) {
    const pieces = part.trim().split(";").map((s) => s.trim());
    const media = (pieces[0] || "").toLowerCase();
    if (!media) continue;

    let specificity = -1;
    if (media === targetType.toLowerCase()) {
      specificity = 3;
      hasExplicitTarget = true;
    } else if (media === targetWildcard) {
      specificity = 2;
    } else if (media === "*/*") {
      specificity = 1;
    } else {
      continue;
    }

    let q = 1.0;
    for (let i = 1; i < pieces.length; i += 1) {
      const m = pieces[i].match(/^q\s*=\s*([0-9.]+)$/i);
      if (m) {
        const parsed = Number(m[1]);
        if (!Number.isNaN(parsed) && parsed >= 0 && parsed <= 1) {
          q = parsed;
        }
      }
    }

    if (specificity > bestSpec || (specificity === bestSpec && q > bestQ)) {
      bestSpec = specificity;
      bestQ = q;
    }
  }

  return { q: bestQ, explicit: hasExplicitTarget };
}

function prefersMarkdown(acceptHeader) {
  const md = parseAcceptQuality(acceptHeader, "text/markdown");
  // Only negotiate Markdown when the client explicitly asks for text/markdown with q > 0.
  if (!md.explicit || md.q <= 0) {
    return false;
  }
  const html = parseAcceptQuality(acceptHeader, "text/html");
  return html.q < 0 || md.q >= html.q;
}

// Returns the redirect target for an owned host that is not already
// https://fijera.com, or null when the request should be served directly.
function canonicalRedirect(url) {
  const host = url.hostname.toLowerCase();
  if (!OWNED_HOSTS.has(host)) {
    return null;
  }
  if (host === CANONICAL_HOST && url.protocol === "https:") {
    return null;
  }
  return `${CANONICAL_ORIGIN}${url.pathname}${url.search}`;
}

function extnameOf(pathname) {
  const base = pathname.slice(pathname.lastIndexOf("/") + 1);
  const dot = base.lastIndexOf(".");
  return dot > 0 ? base.slice(dot).toLowerCase() : "";
}

function basenameOf(pathname) {
  return pathname.slice(pathname.lastIndexOf("/") + 1);
}

function cacheControlFor(pathname, status) {
  if (status !== 200 && status !== 304) {
    return CACHE_NONE;
  }
  return LONG_CACHE_EXTENSIONS.has(extnameOf(pathname)) ? CACHE_LONG : CACHE_SHORT;
}

// Maps a URL pathname to the asset path to look up.
//   { status: 200, assetPath } on success,
//   { status: 400 } for a malformed percent-encoding,
//   { status: 403 } for null bytes, backslashes, or ".." segments.
// "/" and "/dir/" map to index.html; an extensionless path such as
// "/features" maps to "/features.html" (html_handling is "none", so the
// Worker owns clean URLs).
function resolveAssetPath(pathname) {
  let decoded;
  try {
    decoded = decodeURIComponent(pathname);
  } catch {
    return { status: 400 };
  }
  if (decoded.includes("\0") || decoded.includes("\\")) {
    return { status: 403 };
  }
  if (decoded.split("/").some((seg) => seg === "..")) {
    return { status: 403 };
  }
  if (!pathname.startsWith("/")) {
    return { status: 400 };
  }
  if (pathname.endsWith("/")) {
    return { status: 200, assetPath: `${pathname}index.html` };
  }
  if (extnameOf(pathname) === "") {
    return { status: 200, assetPath: `${pathname}.html` };
  }
  return { status: 200, assetPath: pathname };
}

function securityHeaders(url) {
  const headers = new Headers(SECURITY_HEADERS);
  if (url.protocol === "https:") {
    headers.set("Strict-Transport-Security", HSTS_VALUE);
  }
  return headers;
}

function textResponse(url, status, message, method, extra = {}) {
  const headers = securityHeaders(url);
  headers.set("Content-Type", "text/plain; charset=utf-8");
  headers.set("Cache-Control", CACHE_NONE);
  for (const [k, v] of Object.entries(extra)) {
    headers.set(k, v);
  }
  const body = new TextEncoder().encode(message);
  headers.set("Content-Length", String(body.byteLength));
  return new Response(method === "HEAD" ? null : body, { status, headers });
}

function redirectResponse(url, location) {
  const headers = securityHeaders(url);
  headers.set("Location", location);
  headers.set("Cache-Control", CACHE_LONG);
  return new Response(null, { status: 301, headers });
}

async function fetchAsset(env, url, assetPath, conditional) {
  const assetUrl = new URL(url.origin);
  assetUrl.pathname = assetPath;
  const init = { method: "GET" };
  if (conditional) {
    const inm = conditional.get("If-None-Match");
    if (inm) {
      init.headers = { "If-None-Match": inm };
    }
  }
  return env.ASSETS.fetch(new Request(assetUrl.toString(), init));
}

async function discard(response) {
  if (response && response.body) {
    try {
      await response.body.cancel();
    } catch {
      // Body already consumed or closed; nothing to release.
    }
  }
}

async function notFoundResponse(env, url, method) {
  let page;
  try {
    page = await fetchAsset(env, url, NOT_FOUND_PAGE, null);
  } catch {
    page = null;
  }
  if (!page || page.status !== 200) {
    await discard(page);
    return textResponse(url, 404, "404 Not Found\n", method);
  }
  const html = (await page.text()).replaceAll('="./', '="/');
  const body = new TextEncoder().encode(html);
  const headers = securityHeaders(url);
  headers.set("Content-Type", MIME_TYPES[".html"]);
  headers.set("Content-Length", String(body.byteLength));
  headers.set("Cache-Control", CACHE_NONE);
  return new Response(method === "HEAD" ? null : body, { status: 404, headers });
}

function linkHeader(parts) {
  return parts.join(", ");
}

const LLMS_LINK = `<./llms.txt>; rel="describedby"; type="text/markdown"`;
const API_INDEX_LINK = `<./api-index.json>; rel="alternate"; type="application/json"`;

async function handleRequest(request, env) {
  const url = new URL(request.url);
  const method = (request.method || "GET").toUpperCase();

  if (method !== "GET" && method !== "HEAD") {
    return textResponse(url, 405, "Method Not Allowed\n", method, { Allow: "GET, HEAD" });
  }

  const location = canonicalRedirect(url);
  if (location) {
    return redirectResponse(url, location);
  }

  const resolved = resolveAssetPath(url.pathname);
  if (resolved.status === 400) {
    return textResponse(url, 400, "Bad Request\n", method);
  }
  if (resolved.status === 403) {
    return textResponse(url, 403, "Forbidden\n", method);
  }

  let servePath = resolved.assetPath;
  let ext = extnameOf(servePath);
  const accept = request.headers.get("Accept");
  const wantsMarkdown = ext === ".html" && servePath !== NOT_FOUND_PAGE && prefersMarkdown(accept);

  let asset = await fetchAsset(env, url, servePath, wantsMarkdown ? null : request.headers);
  if (asset.status === 404) {
    await discard(asset);
    return notFoundResponse(env, url, method);
  }
  if (asset.status !== 200 && asset.status !== 304) {
    // Preserve unexpected asset statuses instead of collapsing them into a 404.
    const headers = securityHeaders(url);
    headers.set("Cache-Control", CACHE_NONE);
    const ct = asset.headers.get("Content-Type");
    if (ct) headers.set("Content-Type", ct);
    const body = method === "HEAD" ? null : asset.body;
    if (method === "HEAD") await discard(asset);
    return new Response(body, { status: asset.status, headers });
  }

  const headers = securityHeaders(url);
  for (const name of ["ETag", "Last-Modified"]) {
    const v = asset.headers.get(name);
    if (v) headers.set(name, v);
  }

  if (ext === ".html" && servePath !== NOT_FOUND_PAGE) {
    const htmlName = basenameOf(servePath);
    const mdPath = `${servePath.slice(0, -".html".length)}.md`;
    const mdName = basenameOf(mdPath);
    const mdAsset = await fetchAsset(env, url, mdPath, null);
    if (mdAsset.status === 200) {
      headers.set("Vary", "Accept");
      if (wantsMarkdown) {
        await discard(asset);
        asset = mdAsset;
        servePath = mdPath;
        ext = ".md";
        headers.delete("ETag");
        headers.delete("Last-Modified");
        for (const name of ["ETag", "Last-Modified"]) {
          const v = mdAsset.headers.get(name);
          if (v) headers.set(name, v);
        }
        headers.set(
          "Link",
          linkHeader([`<./${htmlName}>; rel="alternate"; type="text/html"`, LLMS_LINK, API_INDEX_LINK])
        );
      } else {
        await discard(mdAsset);
        headers.set(
          "Link",
          linkHeader([`<./${mdName}>; rel="alternate"; type="text/markdown"`, LLMS_LINK, API_INDEX_LINK])
        );
      }
    } else {
      await discard(mdAsset);
    }
  } else if (ext === ".md") {
    const htmlPath = `${servePath.slice(0, -".md".length)}.html`;
    const htmlAsset = await fetchAsset(env, url, htmlPath, null);
    const parts = [];
    if (htmlAsset.status === 200) {
      parts.push(`<./${basenameOf(htmlPath)}>; rel="alternate"; type="text/html"`);
    }
    await discard(htmlAsset);
    parts.push(LLMS_LINK, API_INDEX_LINK);
    headers.set("Link", linkHeader(parts));
  }

  const contentType = MIME_TYPES[ext] || asset.headers.get("Content-Type") || "application/octet-stream";
  headers.set("Content-Type", contentType);
  headers.set("Cache-Control", cacheControlFor(servePath, asset.status));

  if (asset.status === 304) {
    await discard(asset);
    return new Response(null, { status: 304, headers });
  }

  const needsTokens = ext === ".md" || MARKDOWN_TOKEN_FILES.has(basenameOf(servePath));
  if (needsTokens || method === "HEAD") {
    const body = await asset.arrayBuffer();
    headers.set("Content-Length", String(body.byteLength));
    if (needsTokens) {
      headers.set("X-Markdown-Tokens", String(Math.ceil(body.byteLength / 4)));
    }
    return new Response(method === "HEAD" ? null : body, { status: 200, headers });
  }

  const length = asset.headers.get("Content-Length");
  if (length) headers.set("Content-Length", length);
  return new Response(asset.body, { status: 200, headers });
}

async function handleFetch(request, env) {
  try {
    return await handleRequest(request, env);
  } catch {
    const url = new URL(request.url);
    return textResponse(url, 500, "Internal Server Error\n", (request.method || "GET").toUpperCase());
  }
}

export default { fetch: handleFetch };

// Helpers for worker.test.mjs. Exported as a single object because the
// Workers runtime treats every named export of the main module as an
// entrypoint, and plain objects are the safe shape for that.
export const internals = Object.freeze({
  CANONICAL_HOST,
  CANONICAL_ORIGIN,
  OWNED_HOSTS,
  SECURITY_HEADERS,
  HSTS_VALUE,
  MIME_TYPES,
  parseAcceptQuality,
  prefersMarkdown,
  canonicalRedirect,
  resolveAssetPath,
  cacheControlFor,
  handleRequest,
});
