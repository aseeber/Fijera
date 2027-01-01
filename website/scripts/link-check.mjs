#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WEBSITE_DIR = path.resolve(__dirname, "..");
const DIST_DIR = path.join(WEBSITE_DIR, "dist");

const REQUIRED_PAGES = [
  "index.html",
  "features.html",
  "cookbook.html",
  "migration.html",
  "validation.html",
  "404.html",
];

const REQUIRED_IMAGES = [
  "logo.svg",
  "logo-wordmark-dark.svg",
  "logo-wordmark-light.svg",
  "social-preview.png",
  "cookbook-showcase.png",
  "toolbar-fiji-vs-fijera.png",
];

const REQUIRED_AGENT_FILES = [
  "llms.txt",
  "llms-full.txt",
  "api-index.json",
  "index.md",
  "features.md",
  "cookbook.md",
  "migration.md",
  "validation.md",
];

const LEGACY_BRAND_RE = new RegExp("py" + "fiji", "i");

const TEXT_EXTENSIONS = new Set([
  ".html",
  ".css",
  ".mjs",
  ".js",
  ".json",
  ".svg",
  ".md",
  ".txt",
]);

const DIST_SCAN_EXTENSIONS = new Set([".html", ".css", ".js", ".mjs"]);

// Spelled in halves so tools/redaction_sweep.py --check never self-hits.
const FORBIDDEN_ACCOUNT = "And" + "rew";
const FORBIDDEN_FOLDER = "Down" + "loads";
const FORBIDDEN_PATTERNS = [
  {
    name: "home directory",
    regex: new RegExp("[A-Za-z]:[\\\\/]Users[\\\\/]"),
  },
  {
    name: "account name",
    regex: new RegExp(`\\b${FORBIDDEN_ACCOUNT}\\b`),
  },
  {
    name: "user folder",
    regex: new RegExp(`\\b${FORBIDDEN_FOLDER}\\b`),
  },
];

function walkFiles(dir, onDir) {
  const results = [];
  if (!fs.existsSync(dir)) {
    return results;
  }
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  entries.sort((a, b) => a.name.localeCompare(b.name));
  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (onDir) {
        onDir(fullPath, entry.name);
      }
      results.push(...walkFiles(fullPath, onDir));
    } else if (entry.isFile()) {
      results.push(fullPath);
    }
  }
  return results;
}

function relTo(base, target) {
  return path.relative(base, target).replace(/\\/g, "/");
}

function isInsideDir(base, candidate) {
  const resolvedBase = path.resolve(base);
  const resolvedCandidate = path.resolve(candidate);
  const rel = path.relative(resolvedBase, resolvedCandidate);
  return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
}

function stripHtmlComments(html) {
  return html.replace(/<!--[\s\S]*?-->/g, "");
}

function stripCssComments(css) {
  return css.replace(/\/\*[\s\S]*?\*\//g, "");
}

function parseAttributes(attrText) {
  const attrs = new Map();
  const attrRe = /([A-Za-z_:@][A-Za-z0-9_.:-]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
  let match;
  while ((match = attrRe.exec(attrText)) !== null) {
    const name = match[1].toLowerCase();
    const val = match[2] ?? match[3] ?? match[4] ?? "";
    attrs.set(name, val);
  }
  return attrs;
}

function collectHtmlIds(html) {
  const ids = new Set();
  const stripped = stripHtmlComments(html)
    .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, "")
    .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, "");
  const idRe = /\bid\s*=\s*(?:"([^"]+)"|'([^']+)')/gi;
  let match;
  while ((match = idRe.exec(stripped)) !== null) {
    const id = (match[1] ?? match[2] ?? "").trim();
    if (id) {
      ids.add(id);
    }
  }
  return ids;
}

function parseSrcsetUrls(srcsetValue) {
  const urls = [];
  for (const part of srcsetValue.split(",")) {
    const trimmed = part.trim();
    if (!trimmed) {
      continue;
    }
    const urlToken = trimmed.split(/\s+/)[0];
    if (urlToken) {
      urls.push(urlToken);
    }
  }
  return urls;
}

function validateExternalHttps(rawUrl) {
  try {
    const parsed = new URL(rawUrl);
    return parsed.protocol === "https:" && Boolean(parsed.hostname);
  } catch {
    return false;
  }
}

function main() {
  const errors = [];
  const stats = {
    distFilesChecked: 0,
    localTargetsChecked: 0,
    fragmentsChecked: 0,
    externalLinksChecked: 0,
    textFilesSwept: 0,
  };

  if (!fs.existsSync(DIST_DIR) || !fs.statSync(DIST_DIR).isDirectory()) {
    console.error(`ERROR: Missing built output directory: ${DIST_DIR}`);
    process.exit(1);
  }

  for (const page of REQUIRED_PAGES) {
    const p = path.join(DIST_DIR, page);
    if (!fs.existsSync(p) || !fs.statSync(p).isFile()) {
      errors.push(`Missing required dist page: website/dist/${page}`);
    }
  }

  const robotsPath = path.join(DIST_DIR, "robots.txt");
  if (!fs.existsSync(robotsPath) || !fs.statSync(robotsPath).isFile()) {
    errors.push("Missing required dist file: website/dist/robots.txt");
  }

  for (const img of REQUIRED_IMAGES) {
    const p = path.join(DIST_DIR, "assets", "images", img);
    if (!fs.existsSync(p) || !fs.statSync(p).isFile()) {
      errors.push(`Missing required dist image: website/dist/assets/images/${img}`);
    }
  }

  for (const agentFile of REQUIRED_AGENT_FILES) {
    const p = path.join(DIST_DIR, agentFile);
    if (!fs.existsSync(p) || !fs.statSync(p).isFile() || fs.statSync(p).size === 0) {
      errors.push(`Missing or empty agent-friendly dist file: website/dist/${agentFile}`);
    }
  }

  // 1. Scan all website/ text files for LF line endings & redaction patterns.
  const allWebsiteFiles = walkFiles(WEBSITE_DIR, (dirPath, dirName) => {
    if (dirName === "node_modules") {
      errors.push(`Forbidden node_modules directory found: ${relTo(WEBSITE_DIR, dirPath)}`);
    }
  });

  for (const filePath of allWebsiteFiles) {
    const ext = path.extname(filePath).toLowerCase();
    if (!TEXT_EXTENSIONS.has(ext)) {
      continue;
    }
    stats.textFilesSwept += 1;
    const rel = relTo(WEBSITE_DIR, filePath);
    let rawBuf;
    try {
      rawBuf = fs.readFileSync(filePath);
    } catch (err) {
      errors.push(`Unable to read website/${rel}: ${err.message}`);
      continue;
    }
    if (rawBuf.length >= 3 && rawBuf[0] === 0xef && rawBuf[1] === 0xbb && rawBuf[2] === 0xbf) {
      errors.push(`UTF-8 BOM not allowed: website/${rel}`);
    }
    let text;
    try {
      text = new TextDecoder("utf-8", { fatal: true }).decode(rawBuf);
    } catch {
      errors.push(`Invalid UTF-8 in website/${rel}`);
      continue;
    }
    if (text.includes("\r")) {
      errors.push(`Non-LF line ending (CR/CRLF) found in website/${rel}`);
    }
    const lines = text.split("\n");
    for (let i = 0; i < lines.length; i += 1) {
      const line = lines[i];
      for (const pat of FORBIDDEN_PATTERNS) {
        if (pat.regex.test(line)) {
          errors.push(`Redaction hit [${pat.name}] in website/${rel}:${i + 1}`);
        }
      }
      if (LEGACY_BRAND_RE.test(line)) {
        errors.push(`Legacy brand reference in website/${rel}:${i + 1}`);
      }
      for (const ch of line) {
        const cp = ch.codePointAt(0);
        if ((cp >= 0xe0000 && cp <= 0xe007f) || cp === 0x200b || cp === 0x200c || cp === 0x200d || cp === 0xfeff) {
          errors.push(`Hidden Unicode tag/zero-width character (U+${cp.toString(16).toUpperCase()}) in website/${rel}:${i + 1}`);
          break;
        }
      }
    }
  }

  // Binary-safe legacy brand check across all website/ files (including PNG metadata chunks).
  for (const filePath of allWebsiteFiles) {
    const rawLatin1 = fs.readFileSync(filePath).toString("latin1");
    if (LEGACY_BRAND_RE.test(rawLatin1)) {
      errors.push(`Legacy brand byte sequence found in website/${relTo(WEBSITE_DIR, filePath)}`);
    }
  }

  // 2. Collect IDs for every HTML file in website/dist/.
  const distFiles = walkFiles(DIST_DIR);
  const htmlIdsByFile = new Map();

  for (const filePath of distFiles) {
    if (path.extname(filePath).toLowerCase() === ".html") {
      const html = fs.readFileSync(filePath, "utf-8");
      htmlIdsByFile.set(path.resolve(filePath), collectHtmlIds(html));
    }
  }

  function resolveLocalRef(sourceFile, rawRef, contextLabel, { allowFragmentOnly = false, requireAsset = false } = {}) {
    const trimmed = rawRef.trim();
    if (!trimmed) {
      errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): empty target`);
      return;
    }
    if (trimmed.startsWith("//")) {
      errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): protocol-relative external URL forbidden: ${trimmed}`);
      return;
    }
    if (/^http:\/\//i.test(trimmed) || /^https:\/\//i.test(trimmed)) {
      errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): external URL forbidden for asset/local ref: ${trimmed}`);
      return;
    }
    if (/^javascript:/i.test(trimmed) || /^data:/i.test(trimmed) || /^mailto:/i.test(trimmed) || /^tel:/i.test(trimmed)) {
      errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): unsupported scheme in ${trimmed}`);
      return;
    }
    if (trimmed.startsWith("/")) {
      errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): root-relative '/' path forbidden (use relative './...' path): ${trimmed}`);
      return;
    }

    const hashIdx = trimmed.indexOf("#");
    const beforeHash = hashIdx >= 0 ? trimmed.slice(0, hashIdx) : trimmed;
    const rawFragment = hashIdx >= 0 ? trimmed.slice(hashIdx + 1) : "";
    const queryIdx = beforeHash.indexOf("?");
    const relTarget = queryIdx >= 0 ? beforeHash.slice(0, queryIdx) : beforeHash;

    if (!relTarget) {
      if (!allowFragmentOnly) {
        errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): missing path in ${trimmed}`);
        return;
      }
      if (!rawFragment) {
        return;
      }
      const decoded = decodeURIComponent(rawFragment);
      const ids = htmlIdsByFile.get(path.resolve(sourceFile));
      stats.fragmentsChecked += 1;
      if (!ids || !ids.has(decoded)) {
        errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): broken same-page fragment #${decoded}`);
      }
      return;
    }

    let candidate = path.resolve(path.dirname(sourceFile), relTarget);
    if (!isInsideDir(DIST_DIR, candidate)) {
      errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): path escapes website/dist/: ${trimmed}`);
      return;
    }
    if (fs.existsSync(candidate) && fs.statSync(candidate).isDirectory()) {
      candidate = path.join(candidate, "index.html");
    }
    if (!fs.existsSync(candidate) || !fs.statSync(candidate).isFile()) {
      errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): broken target '${trimmed}' -> missing ${relTo(DIST_DIR, candidate)}`);
      return;
    }
    stats.localTargetsChecked += 1;

    if (rawFragment && !requireAsset) {
      if (path.extname(candidate).toLowerCase() !== ".html") {
        errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): fragment #${rawFragment} points to non-HTML file ${relTo(DIST_DIR, candidate)}`);
        return;
      }
      const decoded = decodeURIComponent(rawFragment);
      const ids = htmlIdsByFile.get(path.resolve(candidate));
      stats.fragmentsChecked += 1;
      if (!ids || !ids.has(decoded)) {
        errors.push(`${relTo(DIST_DIR, sourceFile)} (${contextLabel}): broken fragment '${trimmed}' (id '${decoded}' not found in ${relTo(DIST_DIR, candidate)})`);
      }
    }
  }

  function checkCssText(sourceFile, cssText, label) {
    const cleaned = stripCssComments(cssText);
    const urlRe = /url\(\s*([^)]+?)\s*\)/gi;
    let match;
    while ((match = urlRe.exec(cleaned)) !== null) {
      let inner = match[1].trim();
      if ((inner.startsWith('"') && inner.endsWith('"')) || (inner.startsWith("'") && inner.endsWith("'"))) {
        inner = inner.slice(1, -1).trim();
      }
      if (/^data:/i.test(inner)) {
        errors.push(`${relTo(DIST_DIR, sourceFile)} (${label}): inline data: URI not allowed in CSS url(${inner.slice(0, 32)}...)`);
        continue;
      }
      resolveLocalRef(sourceFile, inner, `${label} url()`, { requireAsset: true });
    }
  }

  function checkHtmlFile(filePath) {
    const rawHtml = fs.readFileSync(filePath, "utf-8");
    const noComments = stripHtmlComments(rawHtml);

    // Check <script ...> tags first, including JSON-LD parsing, then remove script bodies.
    const scriptRe = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
    let match;
    while ((match = scriptRe.exec(noComments)) !== null) {
      const attrs = parseAttributes(match[1]);
      if (attrs.has("src")) {
        resolveLocalRef(filePath, attrs.get("src"), "<script src>", { requireAsset: true });
      }
      if ((attrs.get("type") || "").toLowerCase() === "application/ld+json") {
        try {
          const parsedLd = JSON.parse(match[2]);
          if (parsedLd["@context"] !== "https://schema.org") {
            errors.push(`${relTo(DIST_DIR, filePath)}: JSON-LD @context must be https://schema.org`);
          }
        } catch (err) {
          errors.push(`${relTo(DIST_DIR, filePath)}: invalid JSON-LD block: ${err.message}`);
        }
      }
    }

    // Check <style> blocks.
    const styleRe = /<style\b[^>]*>([\s\S]*?)<\/style>/gi;
    while ((match = styleRe.exec(noComments)) !== null) {
      checkCssText(filePath, match[1], "<style>");
    }

    const htmlBody = noComments
      .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, "")
      .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, "");

    const tagRe = /<([A-Za-z][A-Za-z0-9-]*)\b([^>]*)>/g;
    while ((match = tagRe.exec(htmlBody)) !== null) {
      const tag = match[1].toLowerCase();
      const attrs = parseAttributes(match[2]);

      if (attrs.has("style")) {
        errors.push(`${relTo(DIST_DIR, filePath)}: inline style attribute forbidden under strict CSP (<${tag} style=...>)`);
      }

      if (tag === "link" && attrs.has("href")) {
        const href = attrs.get("href");
        const relAttr = (attrs.get("rel") || "").toLowerCase();
        const isAssetRel = /\b(stylesheet|icon|shortcut|preload|modulepreload|manifest|apple-touch-icon)\b/.test(relAttr);
        if (isAssetRel) {
          resolveLocalRef(filePath, href, `<link rel="${relAttr}" href>`, { requireAsset: true });
        } else if (/^https?:\/\//i.test(href) || href.startsWith("//")) {
          if (!validateExternalHttps(href)) {
            errors.push(`${relTo(DIST_DIR, filePath)} (<link href>): invalid external URL ${href}`);
          } else {
            stats.externalLinksChecked += 1;
          }
        } else {
          resolveLocalRef(filePath, href, `<link href>`, { allowFragmentOnly: true });
        }
        continue;
      }

      if ((tag === "a" || tag === "area") && attrs.has("href")) {
        const href = attrs.get("href").trim();
        if (/^mailto:/i.test(href)) {
          if (!href.includes("@")) {
            errors.push(`${relTo(DIST_DIR, filePath)} (<${tag} href>): malformed mailto link ${href}`);
          }
          continue;
        }
        if (/^https?:\/\//i.test(href) || href.startsWith("//")) {
          if (!validateExternalHttps(href)) {
            errors.push(`${relTo(DIST_DIR, filePath)} (<${tag} href>): external link must be valid https:// URL: ${href}`);
          } else {
            stats.externalLinksChecked += 1;
          }
          continue;
        }
        resolveLocalRef(filePath, href, `<${tag} href>`, { allowFragmentOnly: true });
        continue;
      }

      if (attrs.has("src")) {
        resolveLocalRef(filePath, attrs.get("src"), `<${tag} src>`, { requireAsset: true });
      }

      if (attrs.has("srcset")) {
        for (const u of parseSrcsetUrls(attrs.get("srcset"))) {
          resolveLocalRef(filePath, u, `<${tag} srcset>`, { requireAsset: true });
        }
      }

      for (const [attrName, attrVal] of attrs.entries()) {
        if (attrName.startsWith("data-") && attrName.endsWith("-src") && attrVal.trim()) {
          resolveLocalRef(filePath, attrVal, `<${tag} ${attrName}>`, { requireAsset: true });
        }
      }
    }
  }

  function checkJsFile(filePath) {
    const js = fs.readFileSync(filePath, "utf-8");
    const rel = relTo(DIST_DIR, filePath);

    // Reject external CDN ES module imports or script loads inside dist JS.
    const importRe = /\bimport\s*(?:[^"'`]*?\sfrom\s*)?["']([^"']+)["']/g;
    let match;
    while ((match = importRe.exec(js)) !== null) {
      const target = match[1];
      if (/^https?:\/\//i.test(target) || target.startsWith("//")) {
        errors.push(`${rel}: external JS import forbidden: ${target}`);
      } else if (target.startsWith(".") || target.startsWith("/")) {
        resolveLocalRef(filePath, target, "JS import", { requireAsset: true });
      }
    }

    const fetchRe = /\bfetch\(\s*["']([^"']+)["']/g;
    while ((match = fetchRe.exec(js)) !== null) {
      const target = match[1];
      if (/^https?:\/\//i.test(target) || target.startsWith("//")) {
        errors.push(`${rel}: external fetch() forbidden in static dist JS: ${target}`);
      } else {
        // Browser fetch() URLs resolve relative to the HTML document root (DIST_DIR).
        resolveLocalRef(path.join(DIST_DIR, "index.html"), target, "JS fetch()", { requireAsset: true });
      }
    }

    const assetPathRe = /["'](\.{1,2}\/assets\/[^"']+)["']/g;
    while ((match = assetPathRe.exec(js)) !== null) {
      // DOM asset URLs inside browser JS resolve relative to the HTML document root (DIST_DIR).
      resolveLocalRef(path.join(DIST_DIR, "index.html"), match[1], "JS asset string", { requireAsset: true });
    }
  }

  // 3. Walk all dist .html, .css, .js, .mjs files.
  for (const filePath of distFiles) {
    const ext = path.extname(filePath).toLowerCase();
    if (!DIST_SCAN_EXTENSIONS.has(ext)) {
      continue;
    }
    stats.distFilesChecked += 1;
    if (ext === ".html") {
      checkHtmlFile(filePath);
    } else if (ext === ".css") {
      checkCssText(filePath, fs.readFileSync(filePath, "utf-8"), "CSS");
    } else if (ext === ".js" || ext === ".mjs") {
      checkJsFile(filePath);
    }
  }

  // 4. Validate api-index.json and local Markdown links inside llms.txt.
  const apiIndexPath = path.join(DIST_DIR, "api-index.json");
  if (fs.existsSync(apiIndexPath)) {
    try {
      const apiIdx = JSON.parse(fs.readFileSync(apiIndexPath, "utf-8"));
      if (typeof apiIdx.api_count !== "number" || apiIdx.api_count < 247) {
        errors.push(`api-index.json api_count expected >= 247, got ${apiIdx.api_count}`);
      }
      if (apiIdx.domain_count !== 24 || !Array.isArray(apiIdx.domains) || apiIdx.domains.length !== 24) {
        errors.push(`api-index.json expected 24 domains`);
      } else {
        for (const dom of apiIdx.domains) {
          for (const exp of dom.exports || []) {
            if (!exp.sig || typeof exp.sig !== "string" || !exp.sig.includes(exp.name)) {
              errors.push(`api-index.json missing valid signature for ${exp.name}`);
              break;
            }
          }
        }
      }
    } catch (err) {
      errors.push(`api-index.json invalid JSON: ${err.message}`);
    }
  }

  const llmsPath = path.join(DIST_DIR, "llms.txt");
  if (fs.existsSync(llmsPath)) {
    const llmsText = fs.readFileSync(llmsPath, "utf-8");
    const mdLinkRe = /\[[^\]]+\]\((\.\/[^)]+)\)/g;
    let m;
    let llmsLinks = 0;
    while ((m = mdLinkRe.exec(llmsText)) !== null) {
      llmsLinks += 1;
      resolveLocalRef(llmsPath, m[1], "llms.txt link", { requireAsset: true });
    }
    if (llmsLinks < 7) {
      errors.push(`llms.txt expected at least 7 local links, found ${llmsLinks}`);
    }
  }

  // 5. Validate local links and same-file #heading anchors inside built .md mirrors.
  for (const filePath of distFiles) {
    if (path.extname(filePath).toLowerCase() !== ".md") {
      continue;
    }
    const mdText = fs.readFileSync(filePath, "utf-8");
    const strippedFences = mdText.replace(/```[\s\S]*?```/g, "");
    const headingSlugs = new Set();
    for (const hMatch of strippedFences.matchAll(/^#{1,6}\s+(.+)$/gm)) {
      const slug = hMatch[1]
        .toLowerCase()
        .replace(/[^a-z0-9\s-]/g, "")
        .trim()
        .replace(/\s+/g, "-");
      if (slug) {
        headingSlugs.add(slug);
      }
    }
    const linkRe = /\[[^\]]+\]\(([^)]+)\)/g;
    let lm;
    while ((lm = linkRe.exec(strippedFences)) !== null) {
      const target = lm[1].trim();
      if (target.startsWith("#")) {
        const frag = target.slice(1);
        stats.fragmentsChecked += 1;
        if (!headingSlugs.has(frag)) {
          errors.push(
            `${relTo(DIST_DIR, filePath)} (Markdown anchor): broken same-file heading anchor #${frag}`
          );
        }
      } else if (/^https?:\/\//i.test(target)) {
        if (!validateExternalHttps(target)) {
          errors.push(`${relTo(DIST_DIR, filePath)} (Markdown link): invalid external URL ${target}`);
        } else {
          stats.externalLinksChecked += 1;
        }
      } else {
        resolveLocalRef(filePath, target, "Markdown link", { requireAsset: true });
      }
    }
  }

  if (errors.length > 0) {
    console.error(`link-check FAILED with ${errors.length} error(s):`);
    for (const err of errors) {
      console.error(`  - ${err}`);
    }
    process.exit(1);
  }

  console.log(
    `link-check PASSED: ${stats.distFilesChecked} dist asset/page file(s), ` +
      `${stats.localTargetsChecked} local link/asset ref(s), ` +
      `${stats.fragmentsChecked} #fragment anchor(s), ` +
      `${stats.externalLinksChecked} https:// link(s), ` +
      `${stats.textFilesSwept} website/ text file(s) swept for LF + redactions.`
  );
}

main();
