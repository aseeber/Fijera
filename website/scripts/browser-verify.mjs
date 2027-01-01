#!/usr/bin/env node
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WEBSITE_DIR = path.resolve(__dirname, "..");
const DIST_DIR = path.join(WEBSITE_DIR, "dist");

const PAGES = [
  "index.html",
  "features.html",
  "cookbook.html",
  "migration.html",
  "validation.html",
  "404.html",
];

const VIEWPORTS = [
  { name: "desktop", width: 1440, height: 900, deviceScaleFactor: 1, mobile: false },
  { name: "mobile", width: 390, height: 844, deviceScaleFactor: 2, mobile: true },
];

const MIME_TYPES = new Map([
  [".html", "text/html; charset=utf-8"],
  [".md", "text/markdown; charset=utf-8"],
  [".css", "text/css; charset=utf-8"],
  [".js", "application/javascript; charset=utf-8"],
  [".mjs", "application/javascript; charset=utf-8"],
  [".json", "application/json; charset=utf-8"],
  [".svg", "image/svg+xml"],
  [".png", "image/png"],
  [".txt", "text/plain; charset=utf-8"],
]);

const AGENT_ENDPOINTS = [
  "llms.txt",
  "llms-full.txt",
  "api-index.json",
  "index.md",
  "features.md",
  "cookbook.md",
  "migration.md",
  "validation.md",
];

function findChromeBinary() {
  const candidates = [];
  if (process.env.CHROME_PATH) {
    candidates.push(process.env.CHROME_PATH);
  }
  if (process.platform === "win32") {
    candidates.push(
      "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
      "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
      "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
      "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe"
    );
  } else if (process.platform === "darwin") {
    candidates.push(
      "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
      "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
    );
  } else {
    candidates.push(
      "/usr/bin/google-chrome",
      "/usr/bin/chromium",
      "/usr/bin/chromium-browser",
      "/usr/bin/microsoft-edge"
    );
  }
  for (const candidate of candidates) {
    if (candidate && fs.existsSync(candidate)) {
      return candidate;
    }
  }
  throw new Error(
    `No Chrome/Edge binary found. Checked: ${candidates.join(", ")}. Set CHROME_PATH env var.`
  );
}

function isInsideDir(base, target) {
  const resolvedBase = path.resolve(base);
  const resolvedTarget = path.resolve(target);
  const rel = path.relative(resolvedBase, resolvedTarget);
  return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
}

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "DENY",
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
};

function startStaticServer(rootDir) {
  const server = http.createServer((req, res) => {
    const method = req.method || "GET";
    if (method !== "GET" && method !== "HEAD") {
      res.writeHead(405, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Method Not Allowed");
      return;
    }

    let pathname;
    try {
      const parsed = new URL(req.url || "/", "http://127.0.0.1");
      pathname = decodeURIComponent(parsed.pathname);
    } catch {
      res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Bad Request");
      return;
    }

    if (pathname === "/") {
      pathname = "/index.html";
    }
    const relPath = pathname.replace(/^\/+/, "");
    let filePath = path.resolve(rootDir, relPath);

    if (!isInsideDir(rootDir, filePath)) {
      res.writeHead(403, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Forbidden");
      return;
    }

    if (fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
      filePath = path.join(filePath, "index.html");
    }

    if (!fs.existsSync(filePath) || !fs.statSync(filePath).isFile()) {
      const notFoundPath = path.join(rootDir, "404.html");
      if (fs.existsSync(notFoundPath)) {
        const body = fs.readFileSync(notFoundPath);
        res.writeHead(404, { ...SECURITY_HEADERS, "Content-Type": "text/html; charset=utf-8" });
        res.end(method === "HEAD" ? undefined : body);
      } else {
        res.writeHead(404, { ...SECURITY_HEADERS, "Content-Type": "text/plain; charset=utf-8" });
        res.end("Not Found");
      }
      return;
    }

    const ext = path.extname(filePath).toLowerCase();
    const contentType = MIME_TYPES.get(ext) || "application/octet-stream";
    const body = fs.readFileSync(filePath);
    res.writeHead(200, {
      ...SECURITY_HEADERS,
      "Content-Type": contentType,
      "Cache-Control": "no-store",
    });
    res.end(method === "HEAD" ? undefined : body);
  });

  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      if (!addr || typeof addr === "string") {
        reject(new Error("Unexpected server address"));
        return;
      }
      resolve({ server, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function launchHeadlessChrome(chromePath, userDataDir) {
  const args = [
    "--headless=new",
    "--disable-gpu",
    "--remote-debugging-port=0",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-background-networking",
    "--mute-audio",
    `--user-data-dir=${userDataDir}`,
    "about:blank",
  ];

  const proc = spawn(chromePath, args, {
    stdio: ["ignore", "pipe", "pipe"],
    windowsHide: true,
  });

  let stderrBuf = "";
  const wsUrl = await new Promise((resolve, reject) => {
    let settled = false;
    const timeout = setTimeout(() => {
      if (!settled) {
        settled = true;
        reject(new Error(`Timed out waiting for Chrome DevTools WS. stderr:\n${stderrBuf}`));
      }
    }, 20000);

    const checkActivePortFile = () => {
      const portFile = path.join(userDataDir, "DevToolsActivePort");
      if (fs.existsSync(portFile)) {
        const lines = fs.readFileSync(portFile, "utf-8").trim().split(/\r?\n/);
        if (lines.length >= 2 && /^\d+$/.test(lines[0].trim())) {
          return `ws://127.0.0.1:${lines[0].trim()}${lines[1].trim()}`;
        }
      }
      return null;
    };

    const pollInterval = setInterval(() => {
      const found = checkActivePortFile();
      if (found && !settled) {
        settled = true;
        clearTimeout(timeout);
        clearInterval(pollInterval);
        resolve(found);
      }
    }, 100);

    proc.stderr.on("data", (chunk) => {
      stderrBuf += chunk.toString("utf-8");
      const match = /DevTools listening on (ws:\/\/[^\s]+)/.exec(stderrBuf);
      if (match && !settled) {
        settled = true;
        clearTimeout(timeout);
        clearInterval(pollInterval);
        resolve(match[1]);
      }
    });

    proc.once("exit", (code, signal) => {
      if (!settled) {
        settled = true;
        clearTimeout(timeout);
        clearInterval(pollInterval);
        reject(
          new Error(`Chrome exited early (code=${code}, signal=${signal}). stderr:\n${stderrBuf}`)
        );
      }
    });

    proc.once("error", (err) => {
      if (!settled) {
        settled = true;
        clearTimeout(timeout);
        clearInterval(pollInterval);
        reject(err);
      }
    });
  });

  return { proc, wsUrl };
}

class CdpClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.nextId = 1;
    this.pending = new Map();
    this.listeners = new Map();
    this.readyPromise = new Promise((resolve, reject) => {
      this.ws.addEventListener("open", () => resolve());
      this.ws.addEventListener("error", (err) => reject(err));
    });
    this.ws.addEventListener("message", (event) => {
      const msg = JSON.parse(typeof event.data === "string" ? event.data : event.data.toString());
      if (typeof msg.id === "number") {
        const entry = this.pending.get(msg.id);
        if (entry) {
          this.pending.delete(msg.id);
          if (msg.error) {
            entry.reject(new Error(`CDP ${entry.method}: ${msg.error.message}`));
          } else {
            entry.resolve(msg.result);
          }
        }
      } else if (msg.method) {
        const handlers = this.listeners.get(msg.method);
        if (handlers) {
          for (const handler of handlers) {
            handler(msg.params || {});
          }
        }
      }
    });
  }

  async connect() {
    await this.readyPromise;
  }

  on(method, handler) {
    if (!this.listeners.has(method)) {
      this.listeners.set(method, new Set());
    }
    this.listeners.get(method).add(handler);
  }

  once(method, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.listeners.get(method)?.delete(handler);
        reject(new Error(`Timed out waiting for CDP event ${method}`));
      }, timeoutMs);
      const handler = (params) => {
        clearTimeout(timer);
        this.listeners.get(method)?.delete(handler);
        resolve(params);
      };
      this.on(method, handler);
    });
  }

  send(method, params = {}) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`Timed out waiting for CDP response to ${method}`));
      }, 20000);
      this.pending.set(id, {
        method,
        resolve: (val) => {
          clearTimeout(timer);
          resolve(val);
        },
        reject: (err) => {
          clearTimeout(timer);
          reject(err);
        },
      });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async evaluate(expression) {
    const res = await this.send("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (res.exceptionDetails) {
      const desc =
        res.exceptionDetails.exception?.description ||
        res.exceptionDetails.text ||
        "Evaluation error";
      throw new Error(`Page JS evaluation failed: ${desc}`);
    }
    return res.result ? res.result.value : undefined;
  }

  close() {
    if (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING) {
      this.ws.close();
    }
  }
}

async function getPageWsUrl(browserWsUrl) {
  const parsed = new URL(browserWsUrl);
  const httpBase = `http://${parsed.host}`;
  for (let attempt = 0; attempt < 20; attempt += 1) {
    try {
      const res = await fetch(`${httpBase}/json/list`);
      if (res.ok) {
        const targets = await res.json();
        const page = targets.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
        if (page) {
          return page.webSocketDebuggerUrl;
        }
      }
    } catch {
      // Retry briefly while DevTools HTTP listener finishes starting.
    }
    await sleep(100);
  }
  throw new Error(`Unable to obtain page WebSocket debugger URL from ${httpBase}/json/list`);
}

async function killChromeProcess(proc) {
  if (!proc || proc.exitCode !== null || proc.signalCode !== null) {
    return;
  }
  try {
    proc.kill("SIGTERM");
  } catch {
    // Ignore if already exiting.
  }
  for (let i = 0; i < 20; i += 1) {
    if (proc.exitCode !== null || proc.signalCode !== null) {
      return;
    }
    await sleep(50);
  }
  if (process.platform === "win32" && proc.pid) {
    spawnSync("taskkill", ["/PID", String(proc.pid), "/T", "/F"], {
      stdio: "ignore",
      windowsHide: true,
    });
  } else {
    try {
      proc.kill("SIGKILL");
    } catch {
      // Ignore.
    }
  }
}

async function removeDirWithRetry(dirPath) {
  for (let attempt = 0; attempt < 15; attempt += 1) {
    try {
      fs.rmSync(dirPath, { recursive: true, force: true });
      return;
    } catch {
      await sleep(100);
    }
  }
}

async function runPageDomChecks(cdp, pageName, viewportName, expectedApiCount) {
  const baseCheck = await cdp.evaluate(`
    (async () => {
      const errors = [];
      const docEl = document.documentElement;
      const overflow = docEl.scrollWidth > window.innerWidth;
      if (overflow) {
        errors.push("horizontal overflow: scrollWidth=" + docEl.scrollWidth + " > innerWidth=" + window.innerWidth);
      }

      // Verify structured data & agent discovery links
      const ldScript = document.querySelector('script[type="application/ld+json"]');
      if (!ldScript) {
        errors.push("missing JSON-LD script block");
      } else {
        try {
          const ld = JSON.parse(ldScript.textContent || "");
          if (ld["@context"] !== "https://schema.org") {
            errors.push("unexpected JSON-LD @context: " + ld["@context"]);
          }
        } catch (err) {
          errors.push("invalid JSON-LD: " + err.message);
        }
      }
      if (!document.querySelector('link[rel="describedby"][href="./llms.txt"]')) {
        errors.push("missing link[rel=describedby] pointing to ./llms.txt");
      }
      if (${JSON.stringify(pageName !== "404.html")} && !document.querySelector('link[rel="alternate"][type="text/markdown"]')) {
        errors.push("missing link[rel=alternate][type=text/markdown]");
      }

      const imgs = Array.from(document.querySelectorAll("img"));
      for (const img of imgs) {
        if (!img.complete || img.naturalWidth <= 0) {
          errors.push("broken image: src=" + img.getAttribute("src") + " complete=" + img.complete + " naturalWidth=" + img.naturalWidth);
        }
      }

      const wordmark = document.querySelector("[data-brand-wordmark]");
      const initialTheme = docEl.dataset.theme || "";
      const toggle = document.querySelector("[data-theme-toggle]");
      if (toggle) {
        toggle.click();
        await new Promise((r) => setTimeout(r, 200));
        const afterTheme = docEl.dataset.theme || "";
        if (!afterTheme || afterTheme === initialTheme) {
          errors.push("theme toggle did not change data-theme (initial=" + initialTheme + ", after=" + afterTheme + ")");
        }
        if (afterTheme === "light" && wordmark) {
          const wSrc = wordmark.getAttribute("src") || "";
          if (!wSrc.includes("logo-wordmark-light.svg")) {
            errors.push("light theme wordmark did not swap to logo-wordmark-light.svg (got " + wSrc + ")");
          }
        }
        for (const img of Array.from(document.querySelectorAll("img"))) {
          if (!img.complete || img.naturalWidth <= 0) {
            errors.push("broken image after theme toggle (" + afterTheme + "): src=" + img.getAttribute("src"));
          }
        }
        if (docEl.scrollWidth > window.innerWidth) {
          errors.push("horizontal overflow after theme toggle (" + afterTheme + "): " + docEl.scrollWidth + " > " + window.innerWidth);
        }
        // Toggle back to initial theme
        toggle.click();
        await new Promise((r) => setTimeout(r, 200));
        const restoredTheme = docEl.dataset.theme || "";
        if (restoredTheme !== initialTheme) {
          errors.push("second theme toggle did not restore theme (expected=" + initialTheme + ", got=" + restoredTheme + ")");
        }
        for (const img of Array.from(document.querySelectorAll("img"))) {
          if (!img.complete || img.naturalWidth <= 0) {
            errors.push("broken image after restoring theme: src=" + img.getAttribute("src"));
          }
        }
      } else if (${JSON.stringify(pageName !== "404.html")}) {
        errors.push("missing [data-theme-toggle] control");
      }

      // Check tab groups
      const tabGroups = Array.from(document.querySelectorAll("[data-tab-group]"));
      for (let gIdx = 0; gIdx < tabGroups.length; gIdx += 1) {
        const group = tabGroups[gIdx];
        const tabs = Array.from(group.querySelectorAll("[data-tab]"));
        const panels = Array.from(group.querySelectorAll("[data-tab-panel]"));
        if (tabs.length >= 2 && panels.length >= 2) {
          tabs[1].click();
          await new Promise((r) => setTimeout(r, 50));
          const sel0 = tabs[0].getAttribute("aria-selected");
          const sel1 = tabs[1].getAttribute("aria-selected");
          if (sel0 !== "false" || sel1 !== "true") {
            errors.push("tab-group[" + gIdx + "] aria-selected mismatch after click: tab0=" + sel0 + ", tab1=" + sel1);
          }
          const visiblePanels = panels.filter((p) => !p.hidden && getComputedStyle(p).display !== "none");
          if (visiblePanels.length !== 1) {
            errors.push("tab-group[" + gIdx + "] expected 1 visible panel after click, got " + visiblePanels.length);
          }
          const targetKey = tabs[1].dataset.tab;
          if (targetKey && visiblePanels[0] && visiblePanels[0].dataset.tabPanel !== targetKey) {
            errors.push("tab-group[" + gIdx + "] visible panel mismatch: expected=" + targetKey + ", got=" + visiblePanels[0].dataset.tabPanel);
          }
          if (docEl.scrollWidth > window.innerWidth) {
            errors.push("horizontal overflow after switching tab-group[" + gIdx + "]");
          }
          tabs[0].click();
          await new Promise((r) => setTimeout(r, 30));

          // Keyboard tab navigation (ArrowRight, End, Home)
          tabs[0].focus();
          tabs[0].dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
          await new Promise((r) => setTimeout(r, 30));
          if (tabs[1].getAttribute("aria-selected") !== "true") {
            errors.push("tab-group[" + gIdx + "] ArrowRight did not select tab 1");
          }
          tabs[1].dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true }));
          await new Promise((r) => setTimeout(r, 30));
          if (tabs[tabs.length - 1].getAttribute("aria-selected") !== "true") {
            errors.push("tab-group[" + gIdx + "] End did not select last tab");
          }
          tabs[tabs.length - 1].dispatchEvent(new KeyboardEvent("keydown", { key: "Home", bubbles: true }));
          await new Promise((r) => setTimeout(r, 30));
          if (tabs[0].getAttribute("aria-selected") !== "true") {
            errors.push("tab-group[" + gIdx + "] Home did not select first tab");
          }
        }
      }

      // Check Copy page as Markdown button (with mocked clipboard + in-flight fetch deduplication)
      const mdCopyBtn = document.querySelector("[data-md-src]");
      if (mdCopyBtn) {
        const mdSrc = mdCopyBtn.getAttribute("data-md-src");
        let mdCopied = "";
        let resolveCopied = null;
        const makeCopyWaiter = () =>
          new Promise((resolve) => {
            resolveCopied = resolve;
          });
        let copiedReady = makeCopyWaiter();
        Object.defineProperty(navigator, "clipboard", {
          configurable: true,
          value: {
            writeText: async (txt) => {
              mdCopied = txt;
              if (resolveCopied) {
                resolveCopied(txt);
              }
            },
          },
        });
        const rawFetch = window.fetch;
        let mdFetchCount = 0;
        window.fetch = (...args) => {
          if (args[0] === mdSrc) {
            mdFetchCount += 1;
          }
          return rawFetch.apply(window, args);
        };
        try {
          // Trigger prefetch listeners and immediate click to exercise in-flight deduplication
          mdCopyBtn.dispatchEvent(new Event("pointerenter"));
          mdCopyBtn.dispatchEvent(new Event("focus"));
          mdCopyBtn.click();
          const deadline = Date.now() + 5000;
          while (!mdCopied && Date.now() < deadline) {
            if (mdCopyBtn.textContent === "Copy failed") {
              break;
            }
            await Promise.race([copiedReady, new Promise((r) => setTimeout(r, 50))]);
          }
          if (!mdCopied || !mdCopied.startsWith("---\\n")) {
            errors.push(
              "Copy page as Markdown did not copy expected Markdown frontmatter (label=" +
                mdCopyBtn.textContent +
                ", len=" +
                mdCopied.length +
                ")"
            );
          } else {
            // Second click must reuse cached Markdown without issuing another fetch
            mdCopied = "";
            copiedReady = makeCopyWaiter();
            mdCopyBtn.click();
            const cacheDeadline = Date.now() + 2000;
            while (!mdCopied && Date.now() < cacheDeadline) {
              if (mdCopyBtn.textContent === "Copy failed") {
                break;
              }
              await Promise.race([copiedReady, new Promise((r) => setTimeout(r, 50))]);
            }
            if (!mdCopied || !mdCopied.startsWith("---\\n")) {
              errors.push("Cached second Copy page as Markdown click did not copy expected Markdown frontmatter");
            }
          }
          if (mdFetchCount !== 1) {
            errors.push(
              "Copy page as Markdown expected 1 deduplicated fetch for " +
                mdSrc +
                ", got " +
                mdFetchCount
            );
          }
        } finally {
          window.fetch = rawFetch;
        }
      }

      // Check mobile nav toggle, Escape close, and outside-click close on mobile viewport
      if (${JSON.stringify(viewportName === "mobile")}) {
        const navBtn = document.querySelector("[data-nav-toggle]");
        const nav = document.querySelector("[data-site-nav]");
        if (navBtn && nav) {
          navBtn.click();
          if (!nav.classList.contains("is-open") || navBtn.getAttribute("aria-expanded") !== "true") {
            errors.push("mobile nav toggle did not open menu");
          }
          document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
          if (nav.classList.contains("is-open") || navBtn.getAttribute("aria-expanded") !== "false") {
            errors.push("Escape did not close mobile nav");
          }
          navBtn.click();
          document.body.click();
          if (nav.classList.contains("is-open")) {
            errors.push("outside click did not close mobile nav");
          }
        }
      }

      return {
        imgCount: imgs.length,
        tabGroupCount: tabGroups.length,
        errors,
      };
    })()
  `);

  const issues = [...baseCheck.errors];

  if (pageName === "features.html") {
    const apiCheck = await cdp.evaluate(`
      (async () => {
        const expected = ${JSON.stringify(expectedApiCount)};
        const errors = [];
        const countEl = document.querySelector("[data-api-count]");
        const searchEl = document.querySelector("[data-api-search]");
        const domainEls = Array.from(document.querySelectorAll("[data-api-domain]"));
        const entries = Array.from(document.querySelectorAll("[data-api-entry]"));
        const emptyEl = document.querySelector("[data-api-empty]");
        const resetBtn = document.querySelector("[data-api-reset]");

        const parseCount = (el) => {
          if (!el) return NaN;
          const m = /\\d+/.exec(el.textContent || "");
          return m ? Number(m[0]) : NaN;
        };
        const visibleCount = () =>
          entries.filter((e) => !e.hidden && getComputedStyle(e).display !== "none").length;

        if (!countEl || !searchEl || domainEls.length === 0 || entries.length !== expected) {
          errors.push(
            "features.html missing explorer hooks: count=" +
              Boolean(countEl) +
              " search=" +
              Boolean(searchEl) +
              " domain=" +
              domainEls.length +
              " entries=" +
              entries.length +
              " expected=" +
              expected
          );
          return { errors };
        }

        const initialNum = parseCount(countEl);
        if (initialNum !== expected || visibleCount() !== expected) {
          errors.push("initial API count expected " + expected + ", got textCount=" + initialNum + " visible=" + visibleCount());
        }

        // Search filter check (including multi-word out-of-order tokenized queries + UI chrome exclusion)
        for (const q of ["coloc", "ome zarr", "3d segment", "coloc threshold"]) {
          searchEl.value = q;
          searchEl.dispatchEvent(new Event("input", { bubbles: true }));
          await new Promise((r) => setTimeout(r, 40));
          const qNum = parseCount(countEl);
          const qVis = visibleCount();
          if (!(qNum > 0 && qNum < expected) || qVis !== qNum) {
            errors.push("search filter failed for '" + q + "': textCount=" + qNum + " visible=" + qVis);
          }
        }
        // UI button label "Copy" and permalink "#" must not pollute search results
        searchEl.value = "copy";
        searchEl.dispatchEvent(new Event("input", { bubbles: true }));
        await new Promise((r) => setTimeout(r, 30));
        if (!(parseCount(countEl) > 0 && parseCount(countEl) < 50)) {
          errors.push("search for 'copy' matched UI button noise: got " + parseCount(countEl));
        }
        searchEl.value = "#";
        searchEl.dispatchEvent(new Event("input", { bubbles: true }));
        await new Promise((r) => setTimeout(r, 30));
        if (parseCount(countEl) >= 10) {
          errors.push("search for '#' matched permalink noise: got " + parseCount(countEl));
        }

        // '/' keyboard shortcut focuses search input (from body, ignored inside input) + Escape clears
        searchEl.blur();
        document.body.focus();
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "/", bubbles: true }));
        if (document.activeElement !== searchEl) {
          errors.push("'/' shortcut did not focus search input");
        }
        searchEl.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
        await new Promise((r) => setTimeout(r, 30));
        if (searchEl.value !== "" || visibleCount() !== expected) {
          errors.push("Escape inside search input did not clear query and restore " + expected);
        }

        // Per-API signature copy button + unique aria-label check
        let sigCopied = "";
        let resolveSigCopied = null;
        const sigCopiedReady = new Promise((resolve) => {
          resolveSigCopied = resolve;
        });
        Object.defineProperty(navigator, "clipboard", {
          configurable: true,
          value: {
            writeText: async (txt) => {
              sigCopied = txt;
              if (resolveSigCopied) {
                resolveSigCopied(txt);
              }
            },
          },
        });
        const bpBtn = document.querySelector("#api-batch_process button[data-copy-sig]");
        if (!bpBtn) {
          errors.push("missing Copy button on #api-batch_process");
        } else {
          if (!bpBtn.getAttribute("aria-label") || !bpBtn.getAttribute("aria-label").includes("batch_process")) {
            errors.push("missing specific aria-label on #api-batch_process Copy button");
          }
          bpBtn.click();
          const sigDeadline = Date.now() + 2000;
          while (!sigCopied && Date.now() < sigDeadline) {
            if (bpBtn.textContent === "Copy failed") {
              break;
            }
            await Promise.race([sigCopiedReady, new Promise((r) => setTimeout(r, 50))]);
          }
          if (!sigCopied.includes("api.batch_process(")) {
            errors.push("per-API Copy did not copy batch_process signature");
          }
          // Fallback copy must keep keyboard focus on button and clean up textarea even on throw
          Object.defineProperty(navigator, "clipboard", {
            configurable: true,
            value: {
              writeText: async () => {
                throw new Error("NotAllowedError");
              },
            },
          });
          const origExec = document.execCommand;
          try {
            document.execCommand = () => true;
            bpBtn.focus();
            bpBtn.click();
            await new Promise((r) => setTimeout(r, 60));
            if (document.activeElement !== bpBtn) {
              errors.push("fallbackCopy stole keyboard focus from button");
            }
            document.execCommand = () => {
              throw new Error("execCommand unavailable");
            };
            const beforeTa = document.querySelectorAll("textarea").length;
            bpBtn.click();
            await new Promise((r) => setTimeout(r, 60));
            if (document.querySelectorAll("textarea").length !== beforeTa) {
              errors.push("fallbackCopy leaked temporary textarea on execCommand throw");
            }
          } finally {
            document.execCommand = origExec;
          }
        }

        // Zero-match empty state + reset check
        searchEl.value = "zz_nonexistent_symbol_xyz";
        searchEl.dispatchEvent(new Event("input", { bubbles: true }));
        await new Promise((r) => setTimeout(r, 50));
        if (parseCount(countEl) !== 0 || visibleCount() !== 0) {
          errors.push("zero-match search expected 0 visible entries, got " + visibleCount());
        }
        if (!emptyEl || emptyEl.hidden) {
          errors.push("zero-match search did not reveal [data-api-empty]");
        }
        if (!resetBtn) {
          errors.push("missing [data-api-reset] button");
        } else {
          resetBtn.click();
          await new Promise((r) => setTimeout(r, 50));
          if (parseCount(countEl) !== expected || visibleCount() !== expected) {
            errors.push("reset button did not restore " + expected + " count (got " + parseCount(countEl) + ")");
          }
          if (emptyEl && !emptyEl.hidden) {
            errors.push("reset button did not hide [data-api-empty]");
          }
        }

        // Domain filter check (supports <select> or pill buttons)
        const firstDomain = domainEls[0];
        if (firstDomain.tagName === "SELECT") {
          const opts = Array.from(firstDomain.options).filter((o) => o.value && o.value !== "all");
          if (opts.length === 0) {
            errors.push("<select data-api-domain> has no non-all options");
          } else {
            firstDomain.value = opts[0].value;
            firstDomain.dispatchEvent(new Event("change", { bubbles: true }));
            await new Promise((r) => setTimeout(r, 50));
            const domNum = parseCount(countEl);
            const domVis = visibleCount();
            if (!(domNum > 0 && domNum < expected) || domVis !== domNum) {
              errors.push("domain select filter failed: textCount=" + domNum + " visible=" + domVis);
            }
            firstDomain.value = "all";
            if (firstDomain.value !== "all") {
              firstDomain.selectedIndex = 0;
            }
            firstDomain.dispatchEvent(new Event("change", { bubbles: true }));
            await new Promise((r) => setTimeout(r, 50));
          }
        } else {
          const domainBtn = domainEls.find((el) => el.dataset.apiDomain && el.dataset.apiDomain !== "all");
          const allBtn = domainEls.find((el) => el.dataset.apiDomain === "all" || el.dataset.apiDomain === "");
          if (!domainBtn) {
            errors.push("no non-all [data-api-domain] button found");
          } else {
            domainBtn.click();
            await new Promise((r) => setTimeout(r, 50));
            const domNum = parseCount(countEl);
            const domVis = visibleCount();
            if (!(domNum > 0 && domNum < expected) || domVis !== domNum) {
              errors.push("domain pill filter failed: textCount=" + domNum + " visible=" + domVis);
            }
            if (allBtn) {
              allBtn.click();
              await new Promise((r) => setTimeout(r, 50));
            }
          }
        }

        return { errors };
      })()
    `);
    issues.push(...apiCheck.errors);
  }

  if (pageName === "validation.html") {
    const suiteCheck = await cdp.evaluate(`
      (async () => {
        const errors = [];
        const countEl = document.querySelector("[data-suite-count]");
        const filterBtns = Array.from(document.querySelectorAll("[data-suite-filter]"));
        const rows = Array.from(document.querySelectorAll("[data-suite-row]"));

        const parseCount = (el) => {
          if (!el) return NaN;
          const m = /\\d+/.exec(el.textContent || "");
          return m ? Number(m[0]) : NaN;
        };
        const visibleRows = () =>
          rows.filter((r) => !r.hidden && getComputedStyle(r).display !== "none").length;

        if (!countEl || filterBtns.length === 0 || rows.length !== 21) {
          errors.push(
            "validation.html missing suite hooks: count=" +
              Boolean(countEl) +
              " filters=" +
              filterBtns.length +
              " rows=" +
              rows.length
          );
          return { errors };
        }

        if (parseCount(countEl) !== 21 || visibleRows() !== 21) {
          errors.push("initial suite count expected 21, got text=" + parseCount(countEl) + " visible=" + visibleRows());
        }

        const catBtn = filterBtns.find((b) => b.dataset.suiteFilter && b.dataset.suiteFilter !== "all");
        const allBtn = filterBtns.find((b) => b.dataset.suiteFilter === "all");
        if (!catBtn || !allBtn) {
          errors.push("validation.html missing category or all suite filter button");
          return { errors };
        }

        catBtn.click();
        await new Promise((r) => setTimeout(r, 50));
        const filteredNum = parseCount(countEl);
        const filteredVis = visibleRows();
        if (!(filteredNum > 0 && filteredNum < 21) || filteredVis !== filteredNum) {
          errors.push("suite filter failed: textCount=" + filteredNum + " visible=" + filteredVis);
        }

        allBtn.click();
        await new Promise((r) => setTimeout(r, 50));
        if (parseCount(countEl) !== 21 || visibleRows() !== 21) {
          errors.push("resetting suite filter to all did not restore 21");
        }

        return { errors };
      })()
    `);
    issues.push(...suiteCheck.errors);
  }

  return {
    pageName,
    viewportName,
    imgCount: baseCheck.imgCount,
    tabGroupCount: baseCheck.tabGroupCount,
    issues,
  };
}

async function main() {
  if (!fs.existsSync(DIST_DIR) || !fs.statSync(DIST_DIR).isDirectory()) {
    throw new Error(`Missing built website output directory: ${DIST_DIR}`);
  }

  const apiIndexRaw = JSON.parse(
    fs.readFileSync(path.join(DIST_DIR, "api-index.json"), "utf-8")
  );
  const expectedApiCount = Number(apiIndexRaw.api_count);
  if (!Number.isInteger(expectedApiCount) || expectedApiCount < 247) {
    throw new Error(`Unexpected api_count in api-index.json: ${apiIndexRaw.api_count}`);
  }

  const chromePath = findChromeBinary();
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "fijera-cdp-"));

  let server;
  let baseUrl;
  let chromeProc;
  let cdp;

  const failures = [];
  let checksRun = 0;

  try {
    ({ server, baseUrl } = await startStaticServer(DIST_DIR));
    const launched = await launchHeadlessChrome(chromePath, userDataDir);
    chromeProc = launched.proc;

    const pageWsUrl = await getPageWsUrl(launched.wsUrl);
    cdp = new CdpClient(pageWsUrl);
    await cdp.connect();

    await cdp.send("Page.enable");
    await cdp.send("Runtime.enable");
    await cdp.send("Network.enable");

    let httpErrors = [];
    let loadingFailed = [];
    let consoleErrors = [];
    let runtimeExceptions = [];
    let mainDocStatus = null;
    let mainFrameId = null;

    cdp.on("Network.responseReceived", (params) => {
      const status = params.response?.status ?? 0;
      const reqUrl = params.response?.url ?? "";
      if (params.type === "Document" && mainFrameId && params.frameId === mainFrameId) {
        mainDocStatus = status;
      }
      if (status >= 400) {
        httpErrors.push(`${status} ${reqUrl}`);
      }
    });

    cdp.on("Network.loadingFailed", (params) => {
      if (!params.canceled) {
        loadingFailed.push(`${params.type || "resource"}: ${params.errorText || "failed"}`);
      }
    });

    cdp.on("Runtime.consoleAPICalled", (params) => {
      if (params.type === "error") {
        const text = (params.args || []).map((a) => a.value ?? a.description ?? "").join(" ");
        consoleErrors.push(text || "console.error");
      }
    });

    cdp.on("Runtime.exceptionThrown", (params) => {
      const details = params.exceptionDetails || {};
      const text = details.exception?.description || details.text || "uncaught exception";
      runtimeExceptions.push(text);
    });

    const frameTree = await cdp.send("Page.getFrameTree");
    mainFrameId = frameTree.frameTree?.frame?.id || null;

    for (const viewport of VIEWPORTS) {
      await cdp.send("Emulation.setDeviceMetricsOverride", {
        width: viewport.width,
        height: viewport.height,
        deviceScaleFactor: viewport.deviceScaleFactor,
        mobile: viewport.mobile,
      });

      for (const pageName of PAGES) {
        httpErrors = [];
        loadingFailed = [];
        consoleErrors = [];
        runtimeExceptions = [];
        mainDocStatus = null;

        const targetUrl = `${baseUrl}/${pageName}`;
        const loaded = cdp.once("Page.loadEventFired", 15000);
        await cdp.send("Page.navigate", { url: targetUrl });
        await loaded;
        await sleep(150);

        const domRes = await runPageDomChecks(cdp, pageName, viewport.name, expectedApiCount);
        checksRun += 1;

        for (const err of httpErrors) {
          failures.push(`${pageName} [${viewport.name}] HTTP error: ${err}`);
        }
        for (const err of loadingFailed) {
          failures.push(`${pageName} [${viewport.name}] Network.loadingFailed: ${err}`);
        }
        for (const err of consoleErrors) {
          failures.push(`${pageName} [${viewport.name}] console.error: ${err}`);
        }
        for (const err of runtimeExceptions) {
          failures.push(`${pageName} [${viewport.name}] Runtime.exceptionThrown: ${err}`);
        }
        for (const issue of domRes.issues) {
          failures.push(`${pageName} [${viewport.name}] DOM check: ${issue}`);
        }
      }
    }

    // Missing route 404 verification at desktop viewport
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 1440,
      height: 900,
      deviceScaleFactor: 1,
      mobile: false,
    });
    httpErrors = [];
    loadingFailed = [];
    consoleErrors = [];
    runtimeExceptions = [];
    mainDocStatus = null;

    const missingUrl = `${baseUrl}/nonexistent-route-check.html`;
    const missingLoaded = cdp.once("Page.loadEventFired", 15000);
    await cdp.send("Page.navigate", { url: missingUrl });
    await missingLoaded;
    await sleep(150);
    checksRun += 1;

    if (mainDocStatus !== 404) {
      failures.push(`missing-route [${missingUrl}] expected HTTP 404, got ${mainDocStatus}`);
    }
    const unexpectedHttp = httpErrors.filter((msg) => !msg.startsWith(`404 ${missingUrl}`));
    for (const err of unexpectedHttp) {
      failures.push(`missing-route unexpected HTTP error: ${err}`);
    }
    for (const err of loadingFailed) {
      failures.push(`missing-route Network.loadingFailed: ${err}`);
    }
    for (const err of consoleErrors) {
      failures.push(`missing-route console.error: ${err}`);
    }
    for (const err of runtimeExceptions) {
      failures.push(`missing-route Runtime.exceptionThrown: ${err}`);
    }

    // Verify sticky header does not overlap anchor jump targets at desktop and mobile viewports
    for (const vp of VIEWPORTS) {
      await cdp.send("Emulation.setDeviceMetricsOverride", {
        width: vp.width,
        height: vp.height,
        deviceScaleFactor: vp.deviceScaleFactor,
        mobile: vp.mobile,
      });
      for (const anchorCheck of [
        { url: `${baseUrl}/index.html#install`, sel: "#install h2", label: `index.html#install [${vp.name}]` },
        { url: `${baseUrl}/features.html#api-colocalize`, sel: "#api-colocalize", label: `features.html#api-colocalize [${vp.name}]` },
      ]) {
        const blankLoaded = cdp.once("Page.loadEventFired", 15000);
        await cdp.send("Page.navigate", { url: "about:blank" });
        await blankLoaded;
        const loadedAnchor = cdp.once("Page.loadEventFired", 15000);
        await cdp.send("Page.navigate", { url: anchorCheck.url });
        await loadedAnchor;
        await sleep(200);
        const overlapRes = await cdp.evaluate(`(() => {
          const hdr = document.querySelector(".site-header").getBoundingClientRect();
          const el = document.querySelector(${JSON.stringify(anchorCheck.sel)}).getBoundingClientRect();
          return { headerBottom: hdr.bottom, targetTop: el.top };
        })()`);
        checksRun += 1;
        if (overlapRes.targetTop < overlapRes.headerBottom - 1) {
          failures.push(
            `sticky header overlaps ${anchorCheck.label}: targetTop=${overlapRes.targetTop.toFixed(1)} < headerBottom=${overlapRes.headerBottom.toFixed(1)}`
          );
        }
      }
    }
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 1440,
      height: 900,
      deviceScaleFactor: 1,
      mobile: false,
    });

    // Verify progressive WebMCP tool registration + malformed URL hash resilience on features.html
    const webMcpScript = await cdp.send("Page.addScriptToEvaluateOnNewDocument", {
      source: `
        window.__webMcpTools = {};
        document.modelContext = {
          registerTool: async (def) => { window.__webMcpTools[def.name] = def; }
        };
      `,
    });
    runtimeExceptions = [];
    const badHashBlank = cdp.once("Page.loadEventFired", 15000);
    await cdp.send("Page.navigate", { url: "about:blank" });
    await badHashBlank;
    const badHashLoaded = cdp.once("Page.loadEventFired", 15000);
    await cdp.send("Page.navigate", { url: `${baseUrl}/features.html#%E0%A4%A` });
    await badHashLoaded;
    await sleep(150);
    const badHashMcpNames = await cdp.evaluate("Object.keys(window.__webMcpTools || {})");
    checksRun += 1;
    if (runtimeExceptions.length > 0 || !badHashMcpNames.includes("search_fijera_api")) {
      failures.push(
        `malformed URL hash broke initialization on features.html: exceptions=${JSON.stringify(runtimeExceptions)}, tools=${JSON.stringify(badHashMcpNames)}`
      );
    }
    const mcpLoaded = cdp.once("Page.loadEventFired", 15000);
    await cdp.send("Page.navigate", { url: `${baseUrl}/index.html` });
    await mcpLoaded;
    await sleep(200);
    const mcpResult = await cdp.evaluate(`(async () => {
      const tools = window.__webMcpTools || {};
      const names = Object.keys(tools);
      const apiRes = tools.search_fijera_api ? await tools.search_fijera_api.execute({ query: "ome zarr", limit: 10 }) : null;
      const instRes = tools.get_fijera_install_commands ? await tools.get_fijera_install_commands.execute({ mode: "headless" }) : null;
      const mapRes = tools.get_fiji_migration_mapping ? await tools.get_fiji_migration_mapping.execute({ plugin: "TrackMate" }) : null;
      return {
        names,
        apiCount: apiRes ? apiRes.matches.length : 0,
        hasSig: Boolean(apiRes && apiRes.matches[0] && apiRes.matches[0].signature),
        headlessCmd: instRes && instRes.install_modes[0] ? instRes.install_modes[0].command : "",
        trackmateCount: mapRes ? mapRes.mappings.length : 0,
      };
    })()`);
    await cdp.send("Page.removeScriptToEvaluateOnNewDocument", { identifier: webMcpScript.identifier });
    checksRun += 1;
    if (
      !mcpResult.names.includes("search_fijera_api") ||
      mcpResult.apiCount < 1 ||
      !mcpResult.hasSig ||
      mcpResult.headlessCmd !== "pip install fijera" ||
      mcpResult.trackmateCount !== 1
    ) {
      failures.push(`WebMCP progressive tool check failed: ${JSON.stringify(mcpResult)}`);
    }

    // Verify agent-friendly static endpoints return HTTP 200 with expected content
    for (const ep of AGENT_ENDPOINTS) {
      const res = await fetch(`${baseUrl}/${ep}`);
      if (res.status !== 200) {
        failures.push(`agent endpoint /${ep} returned HTTP ${res.status}`);
      } else {
        const txt = await res.text();
        if (!txt.trim()) {
          failures.push(`agent endpoint /${ep} returned empty body`);
        }
      }
    }
  } finally {
    if (cdp) {
      cdp.close();
    }
    await killChromeProcess(chromeProc);
    if (server) {
      await new Promise((resolve) => server.close(() => resolve()));
    }
    await removeDirWithRetry(userDataDir);
  }

  if (failures.length > 0) {
    console.error(`browser-verify FAILED with ${failures.length} failure(s):`);
    for (const f of failures) {
      console.error(`  - ${f}`);
    }
    process.exit(1);
  }

  console.log(
    `browser-verify PASSED: ${checksRun} page/viewport checks across ${PAGES.length} pages + 404 route check (0 HTTP>=400, 0 loadingFailed, 0 console.error, 0 exceptions, 100% images loaded in Dark & Light modes).`
  );
}

main().catch((err) => {
  console.error(`browser-verify ERROR: ${err.stack || err.message}`);
  process.exit(1);
});
