import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const DIST_DIR = path.resolve(__dirname, "..", "dist");

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".md": "text/markdown; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".xml": "application/xml; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".txt": "text/plain; charset=utf-8",
};

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY",
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
};

function parsePort(argv) {
  let port = 4173;
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === "--port") {
      if (i + 1 >= argv.length) {
        throw new Error("--port requires an integer value");
      }
      port = Number(argv[i + 1]);
      i += 1;
    } else if (argv[i].startsWith("--port=")) {
      port = Number(argv[i].slice("--port=".length));
    }
  }
  if (!Number.isInteger(port) || port < 0 || port > 65535) {
    throw new Error(`Invalid port number: ${port}`);
  }
  return port;
}

// RFC 9110 §12.5.1 quality lookup respecting media-range specificity (exact > type/* > */*).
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

function resolveDistPath(rawUrlPath) {
  let decoded;
  try {
    decoded = decodeURIComponent(rawUrlPath);
  } catch {
    return { status: 400, filePath: null };
  }

  // Reject null bytes and explicit traversal segments before path.resolve
  if (decoded.includes("\0") || decoded.includes("\\")) {
    return { status: 403, filePath: null };
  }
  const segments = decoded.split("/");
  if (segments.some((seg) => seg === "..")) {
    return { status: 403, filePath: null };
  }

  const relative = decoded.replace(/^\/+/, "");
  const candidate = path.resolve(DIST_DIR, relative || "index.html");
  const distPrefix = DIST_DIR.endsWith(path.sep) ? DIST_DIR : DIST_DIR + path.sep;
  if (candidate !== DIST_DIR && !candidate.startsWith(distPrefix)) {
    return { status: 403, filePath: null };
  }

  let target = candidate;
  if (fs.existsSync(target) && fs.statSync(target).isDirectory()) {
    target = path.join(target, "index.html");
  }
  if (!fs.existsSync(target) || !fs.statSync(target).isFile()) {
    return { status: 404, filePath: null };
  }
  return { status: 200, filePath: target };
}

function sendTextStatus(res, status, message, reqMethod) {
  const body = Buffer.from(message, "utf8");
  res.writeHead(status, {
    ...SECURITY_HEADERS,
    "Content-Type": "text/plain; charset=utf-8",
    "Content-Length": String(body.length),
    "Cache-Control": "no-store",
  });
  if (reqMethod === "HEAD") {
    res.end();
  } else {
    res.end(body);
  }
}

function send404(res, reqMethod) {
  const notFoundPage = path.join(DIST_DIR, "404.html");
  if (fs.existsSync(notFoundPage)) {
    const body = fs.readFileSync(notFoundPage);
    res.writeHead(404, {
      ...SECURITY_HEADERS,
      "Content-Type": MIME_TYPES[".html"],
      "Content-Length": String(body.length),
      "Cache-Control": "no-store",
    });
    if (reqMethod === "HEAD") {
      res.end();
    } else {
      res.end(body);
    }
    return;
  }
  sendTextStatus(res, 404, "404 Not Found\n", reqMethod);
}

function main() {
  if (!fs.existsSync(DIST_DIR)) {
    console.error(`Missing build directory: ${DIST_DIR}. Run 'node website/scripts/build.mjs' first.`);
    process.exit(1);
  }

  const port = parsePort(process.argv.slice(2));
  const server = http.createServer((req, res) => {
    const reqMethod = (req.method || "GET").toUpperCase();
    if (reqMethod !== "GET" && reqMethod !== "HEAD") {
      sendTextStatus(res, 405, "Method Not Allowed\n", reqMethod);
      return;
    }

    const rawReqPath = (req.url || "/").split("?")[0].split("#")[0];
    let decodedRawPath;
    try {
      decodedRawPath = decodeURIComponent(rawReqPath);
    } catch {
      sendTextStatus(res, 400, "Bad Request\n", reqMethod);
      return;
    }
    if (
      decodedRawPath.includes("\0") ||
      decodedRawPath.includes("\\") ||
      decodedRawPath.split("/").some((seg) => seg === "..")
    ) {
      sendTextStatus(res, 403, "Forbidden\n", reqMethod);
      return;
    }

    let urlPath = "/";
    try {
      const parsed = new URL(req.url || "/", "http://127.0.0.1");
      urlPath = parsed.pathname;
    } catch {
      sendTextStatus(res, 400, "Bad Request\n", reqMethod);
      return;
    }

    const resolved = resolveDistPath(urlPath);
    if (resolved.status === 403 || resolved.status === 400) {
      sendTextStatus(
        res,
        resolved.status,
        resolved.status === 403 ? "Forbidden\n" : "Bad Request\n",
        reqMethod
      );
      return;
    }
    if (resolved.status === 404 || !resolved.filePath) {
      send404(res, reqMethod);
      return;
    }

    let servePath = resolved.filePath;
    let ext = path.extname(servePath).toLowerCase();
    const baseName = path.basename(servePath);
    const headers = {
      ...SECURITY_HEADERS,
      "Cache-Control": "no-store",
    };

    if (ext === ".html") {
      const mdCandidate = servePath.slice(0, -".html".length) + ".md";
      if (fs.existsSync(mdCandidate) && fs.statSync(mdCandidate).isFile()) {
        headers["Vary"] = "Accept";
        const mdRelName = path.basename(mdCandidate);
        if (prefersMarkdown(req.headers.accept)) {
          servePath = mdCandidate;
          ext = ".md";
          headers["Link"] =
            `<./${baseName}>; rel="alternate"; type="text/html", ` +
            `<./llms.txt>; rel="describedby"; type="text/markdown", ` +
            `<./api-index.json>; rel="alternate"; type="application/json"`;
        } else {
          headers["Link"] =
            `<./${mdRelName}>; rel="alternate"; type="text/markdown", ` +
            `<./llms.txt>; rel="describedby"; type="text/markdown", ` +
            `<./api-index.json>; rel="alternate"; type="application/json"`;
        }
      }
    } else if (ext === ".md") {
      const htmlCandidate = servePath.slice(0, -".md".length) + ".html";
      const htmlLink =
        fs.existsSync(htmlCandidate) && fs.statSync(htmlCandidate).isFile()
          ? `<./${path.basename(htmlCandidate)}>; rel="alternate"; type="text/html", `
          : "";
      headers["Link"] =
        `${htmlLink}<./llms.txt>; rel="describedby"; type="text/markdown", ` +
        `<./api-index.json>; rel="alternate"; type="application/json"`;
    }

    const data = fs.readFileSync(servePath);
    const contentType = MIME_TYPES[ext] || "application/octet-stream";
    headers["Content-Type"] = contentType;
    headers["Content-Length"] = String(data.length);
    if (ext === ".md" || baseName === "llms.txt" || baseName === "llms-full.txt") {
      headers["X-Markdown-Tokens"] = String(Math.ceil(data.length / 4));
    }

    res.writeHead(200, headers);
    if (reqMethod === "HEAD") {
      res.end();
    } else {
      res.end(data);
    }
  });

  const shutdown = () => {
    server.close(() => process.exit(0));
  };
  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);

  server.listen(port, "127.0.0.1", () => {
    const addr = server.address();
    const actualPort = typeof addr === "object" && addr ? addr.port : port;
    console.log(`Serving Fijera website at http://127.0.0.1:${actualPort}/`);
  });
}

main();
