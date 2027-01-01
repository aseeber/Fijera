import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WEBSITE_DIR = path.resolve(__dirname, "..");
const REPO_ROOT = path.resolve(WEBSITE_DIR, "..");
const SRC_DIR = path.join(WEBSITE_DIR, "src");
const DIST_DIR = path.join(WEBSITE_DIR, "dist");
const DOCS_IMAGES_DIR = path.join(REPO_ROOT, "docs", "images");

const EXPECTED_IMAGES = [
  "logo.svg",
  "logo-wordmark-dark.svg",
  "logo-wordmark-light.svg",
  "social-preview.png",
  "cookbook-showcase.png",
  "toolbar-fiji-vs-fijera.png",
];

// Assembled in halves so the website tree contains zero legacy name literals.
const LEGACY_BRAND_RE = new RegExp("py" + "fiji", "i");
const LEGACY_ALIAS_TUPLE_RE = new RegExp(
  "\\('Python',\\s*'Fijera',\\s*'fijera',\\s*'Py" + "Fiji',\\s*'py" + "fiji',\\s*'PythonExtension'\\)",
  "g"
);

function writeUtf8Lf(filePath, content) {
  const normalized = content.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, normalized, "utf8");
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderInlineCodeHtml(text) {
  return String(text)
    .split(/(`[^`]+`)/g)
    .map((part) => {
      if (part.startsWith("`") && part.endsWith("`") && part.length >= 2) {
        return `<code>${escapeHtml(part.slice(1, -1))}</code>`;
      }
      return escapeHtml(part);
    })
    .join("");
}

function serializeJsonLd(obj) {
  return JSON.stringify(obj).replace(/<\//g, "<\\/");
}

function slugifyDomain(title) {
  return title
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, "")
    .trim()
    .replace(/\s+/g, "-");
}

function sanitizePublicSignature(sig) {
  return sig.replace(
    LEGACY_ALIAS_TUPLE_RE,
    "('Python', 'Fijera', 'fijera', 'PythonExtension', ...)"
  );
}

function parsePyprojectVersion(pyprojectText) {
  const m = pyprojectText.match(/^version\s*=\s*"([^"]+)"/m);
  if (!m) {
    throw new Error("Could not extract [project].version from pyproject.toml");
  }
  return m[1].trim();
}

function parseCitationCff(cffText, fallbackVersion) {
  const getScalar = (key) => {
    const re = new RegExp(`^${key}:\\s*(.+)$`, "m");
    const m = cffText.match(re);
    if (!m) return "";
    return m[1].trim().replace(/^["']|["']$/g, "");
  };

  const title = getScalar("title") || "Fijera";
  const version = getScalar("version") || fallbackVersion;
  const url = getScalar("repository-code") || getScalar("url") || "https://github.com/aseeber/Fijera";
  const licenseName = getScalar("license") || "LicenseRef-MITNC-1.0";
  const dateReleased = getScalar("date-released");
  const yearMatch = dateReleased.match(/\b(19|20)\d{2}\b/);
  const year = yearMatch ? yearMatch[0] : "2026";
  const doi = getScalar("doi")
    .replace(/^https?:\/\/doi\.org\//i, "")
    .replace(/^doi:/i, "")
    .trim();

  const authors = [];
  const authorsBlock = cffText.match(/^authors:\s*\n((?:[ \t]+.*\n?)+)/m);
  if (authorsBlock) {
    const lines = authorsBlock[1].split(/\r?\n/);
    let current = null;
    for (const rawLine of lines) {
      if (!rawLine.trim()) continue;
      if (/^[ \t]*-\s+/.test(rawLine)) {
        if (current) authors.push(current);
        current = {};
        const rest = rawLine.replace(/^[ \t]*-\s+/, "");
        const kv = rest.match(/^([^:]+):\s*(.+)$/);
        if (kv) {
          current[kv[1].trim()] = kv[2].trim().replace(/^["']|["']$/g, "");
        }
      } else if (current && /^[ \t]+/.test(rawLine)) {
        const kv = rawLine.trim().match(/^([^:]+):\s*(.+)$/);
        if (kv) {
          current[kv[1].trim()] = kv[2].trim().replace(/^["']|["']$/g, "");
        }
      }
    }
    if (current) authors.push(current);
  }
  if (authors.length === 0) {
    authors.push({ "family-names": "Seeber", "given-names": "A." });
  }

  const slug = (s) =>
    String(s)
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "");

  const bibAuthor = authors
    .map((a) => {
      if (a["family-names"] && a["given-names"]) {
        return `${a["family-names"]}, ${a["given-names"]}`;
      }
      return a.name || a["family-names"] || a["given-names"] || "Seeber, A.";
    })
    .join(" and ");

  const firstFamily =
    authors[0]["family-names"] || authors[0].name || authors[0]["given-names"] || "author";
  const citeKey = [slug(firstFamily), slug(title), year].filter(Boolean).join("_") || "fijera";

  const bibFields = [
    ["author", bibAuthor],
    ["title", title],
    ["version", version],
    ["year", year],
  ];
  if (doi) bibFields.push(["doi", doi]);
  if (url) bibFields.push(["url", url]);
  if (licenseName) bibFields.push(["license", licenseName]);

  const bibtex = `@software{${citeKey},\n${bibFields
    .map(([k, v]) => `  ${k} = {${v}}`)
    .join(",\n")}\n}`;

  const textAuthors = authors.map((a) => {
    if (a["given-names"] && a["family-names"]) {
      return `${a["given-names"]} ${a["family-names"]}`;
    }
    return a.name || a["family-names"] || a["given-names"] || "A. Seeber";
  });
  let authorStr = textAuthors[0];
  if (textAuthors.length === 2) {
    authorStr = `${textAuthors[0]} and ${textAuthors[1]}`;
  } else if (textAuthors.length > 2) {
    authorStr = `${textAuthors.slice(0, -1).join(", ")}, and ${textAuthors[textAuthors.length - 1]}`;
  }

  const textParts = [`${authorStr} (${year}).`, `${title} (version ${version}) [Software].`];
  if (licenseName) textParts.push(`${licenseName} License.`);
  if (doi) textParts.push(`https://doi.org/${doi}.`);
  if (url) textParts.push(`${url}.`);
  const plainText = textParts.join(" ");

  return { bibtex, plainText, dateReleased, year, authorStr, url };
}

function parseApiReference(mdText) {
  const lines = mdText.replace(/\r\n/g, "\n").split("\n");
  const indexSlugs = new Map();
  let inIndex = false;
  for (const line of lines) {
    if (line === "## Domain Index") {
      inIndex = true;
      continue;
    }
    if (inIndex) {
      if (line.startsWith("## ")) {
        inIndex = false;
      } else {
        const m = line.match(/^- \[([^\]]+)\]\(#([^)]+)\)\s+\((\d+)\)/);
        if (m) {
          indexSlugs.set(m[1].trim(), { slug: m[2].trim(), count: Number(m[3]) });
        }
      }
    }
  }

  const domains = [];
  let currentDomain = null;
  let currentEntry = null;
  let inCode = false;
  let codeLines = [];
  let pendingSummary = [];

  const flushEntry = () => {
    if (currentEntry && currentDomain) {
      currentEntry.summary = pendingSummary.join(" ").replace(/\s+/g, " ").trim();
      currentEntry.signature = sanitizePublicSignature(currentEntry.signature);
      currentDomain.entries.push(currentEntry);
      currentEntry = null;
      pendingSummary = [];
    }
  };

  for (const line of lines) {
    if (line.startsWith("## ")) {
      const heading = line.slice(3).trim();
      if (heading === "Domain Index") continue;
      flushEntry();
      const idxInfo = indexSlugs.get(heading);
      const slug = idxInfo ? idxInfo.slug : slugifyDomain(heading);
      currentDomain = {
        title: heading,
        slug,
        description: "",
        entries: [],
      };
      domains.push(currentDomain);
      inCode = false;
      codeLines = [];
      pendingSummary = [];
      continue;
    }

    if (!currentDomain) continue;

    if (line.startsWith("### `") && line.endsWith("`")) {
      flushEntry();
      const fnName = line.slice(5, -1).trim();
      currentEntry = {
        name: fnName,
        id: `api-${fnName}`,
        signature: "",
        summary: "",
      };
      inCode = false;
      codeLines = [];
      pendingSummary = [];
      continue;
    }

    if (currentEntry) {
      if (line.startsWith("```python")) {
        inCode = true;
        codeLines = [];
        continue;
      }
      if (inCode) {
        if (line.startsWith("```")) {
          inCode = false;
          currentEntry.signature = codeLines.join("\n").trim();
        } else {
          codeLines.push(line);
        }
        continue;
      }
      if (line.trim()) {
        pendingSummary.push(line.trim());
      }
    } else if (!currentDomain.description && line.trim()) {
      currentDomain.description = line.trim();
    }
  }
  flushEntry();

  const totalEntries = domains.reduce((acc, d) => acc + d.entries.length, 0);
  if (domains.length !== 24) {
    throw new Error(`Expected 24 API domains in docs/api-reference.md, found ${domains.length}`);
  }
  if (totalEntries < 247) {
    throw new Error(`Expected >= 247 API exports in docs/api-reference.md, found ${totalEntries}`);
  }
  for (const d of domains) {
    const idxInfo = indexSlugs.get(d.title);
    if (idxInfo && idxInfo.count !== d.entries.length) {
      throw new Error(
        `Domain count mismatch for "${d.title}": index=${idxInfo.count}, parsed=${d.entries.length}`
      );
    }
  }

  return { domains, totalEntries };
}

function renderInstallTabs(installTabs) {
  const buttons = installTabs
    .map(
      (tab, idx) =>
        `<button type="button" class="tab-btn" role="tab" id="tab-install-${escapeHtml(
          tab.id
        )}" aria-controls="panel-install-${escapeHtml(tab.id)}" data-tab="${escapeHtml(
          tab.id
        )}" aria-selected="${idx === 0 ? "true" : "false"}">${escapeHtml(tab.label)}</button>`
    )
    .join("\n        ");

  const panels = installTabs
    .map(
      (tab, idx) =>
        `<div class="tab-panel" role="tabpanel" id="panel-install-${escapeHtml(
          tab.id
        )}" aria-labelledby="tab-install-${escapeHtml(tab.id)}" data-tab-panel="${escapeHtml(
          tab.id
        )}"${idx === 0 ? "" : " hidden"}>
        <p class="small"><span class="badge">${escapeHtml(tab.badge)}</span> ${escapeHtml(tab.summary)}</p>
        <div class="code-wrap">
          <button type="button" class="copy-btn" data-copy-target="#install-cmd-${escapeHtml(tab.id)}">Copy</button>
          <pre><code id="install-cmd-${escapeHtml(tab.id)}">${escapeHtml(tab.command)}</code></pre>
        </div>
      </div>`
    )
    .join("\n      ");

  return `<div class="tab-box" data-tab-group="install">
      <div class="tab-list" role="tablist" aria-label="Installation modes">
        ${buttons}
      </div>
      ${panels}
    </div>`;
}

function renderSurfaceTabs(surfaceTabs) {
  const buttons = surfaceTabs
    .map(
      (tab, idx) =>
        `<button type="button" class="tab-btn" role="tab" id="tab-surface-${escapeHtml(
          tab.id
        )}" aria-controls="panel-surface-${escapeHtml(tab.id)}" data-tab="${escapeHtml(
          tab.id
        )}" aria-selected="${idx === 0 ? "true" : "false"}">${escapeHtml(tab.label)}</button>`
    )
    .join("\n        ");

  const panels = surfaceTabs
    .map(
      (tab, idx) =>
        `<div class="tab-panel" role="tabpanel" id="panel-surface-${escapeHtml(
          tab.id
        )}" aria-labelledby="tab-surface-${escapeHtml(tab.id)}" data-tab-panel="${escapeHtml(
          tab.id
        )}"${idx === 0 ? "" : " hidden"}>
        <p class="small muted">${escapeHtml(tab.summary)}</p>
        <div class="code-wrap">
          <button type="button" class="copy-btn" data-copy-target="#surface-code-${escapeHtml(tab.id)}">Copy</button>
          <pre><code id="surface-code-${escapeHtml(tab.id)}">${escapeHtml(tab.code)}</code></pre>
        </div>
      </div>`
    )
    .join("\n      ");

  return `<div class="tab-box" data-tab-group="surfaces">
      <div class="tab-list" role="tablist" aria-label="Code surfaces">
        ${buttons}
      </div>
      ${panels}
    </div>`;
}

function renderEvidenceCards(cards) {
  return cards
    .map((item) => {
      const linkHtml = item.href
        ? `\n        <a class="stat-link" href="${escapeHtml(item.href)}">${escapeHtml(
            item.linkLabel || "Details"
          )} &rarr;</a>`
        : "";
      return `<article class="card">
        <div class="stat-metric">${escapeHtml(item.metric)}</div>
        <div class="stat-label">${escapeHtml(item.label)}</div>
        <p class="stat-detail">${escapeHtml(item.detail)}</p>${linkHtml}
      </article>`;
    })
    .join("\n      ");
}

function renderComparisonRows(rows) {
  return rows
    .map(
      (row) => `<tr>
            <td><strong>${escapeHtml(row.tool)}</strong></td>
            <td>${escapeHtml(row.jvm)}</td>
            <td>${escapeHtml(row.bestFor)}</td>
            <td>${escapeHtml(row.interchange)}</td>
          </tr>`
    )
    .join("\n          ");
}

function renderArchitectureCards(cards) {
  return cards
    .map(
      (card) => `<article class="card">
        <h3>${renderInlineCodeHtml(card.title)}</h3>
        <p class="small">${renderInlineCodeHtml(card.summary)}</p>
      </article>`
    )
    .join("\n      ");
}

function renderApiDomainPills(domains, totalEntries) {
  const pills = [
    `<button type="button" class="pill-btn is-active" data-api-domain="all" aria-pressed="true">All (${totalEntries})</button>`,
  ];
  for (const d of domains) {
    pills.push(
      `<button type="button" class="pill-btn" data-api-domain="${escapeHtml(d.slug)}" aria-pressed="false">${escapeHtml(
        d.title
      )} (${d.entries.length})</button>`
    );
  }
  return pills.join("\n      ");
}

function renderApiSections(domains) {
  return domains
    .map((domain) => {
      const entriesHtml = domain.entries
        .map(
          (entry) =>
            `<article class="api-entry" id="${escapeHtml(entry.id)}" data-api-entry="${escapeHtml(
              entry.name
            )}"><header><h4><code>${escapeHtml(
              entry.name
            )}</code></h4><span><button type="button" data-copy-sig aria-label="Copy ${escapeHtml(
              entry.name
            )} signature" title="Copy signature">Copy</button><a href="#${escapeHtml(
              entry.id
            )}" aria-label="Permalink to ${escapeHtml(
              entry.name
            )}">#</a></span></header><pre><code>${escapeHtml(
              entry.signature
            )}</code></pre><p>${renderInlineCodeHtml(entry.summary)}</p></article>`
        )
        .join("\n");

      return `<section class="api-section" id="${escapeHtml(domain.slug)}" data-api-section="${escapeHtml(
        domain.slug
      )}">
      <div class="api-section-head">
        <div>
          <h3>${escapeHtml(domain.title)} <span class="badge">${domain.entries.length}</span></h3>
          <p class="small muted">${renderInlineCodeHtml(domain.description)}</p>
        </div>
        <a class="small" href="#${escapeHtml(domain.slug)}">Section link</a>
      </div>
      <div class="api-grid">
${entriesHtml}
      </div>
    </section>`;
    })
    .join("\n");
}

function renderCookbookCards(workflows, apiNames) {
  return workflows
    .map((wf) => {
      const apis = wf.apis
        .map((fn) =>
          apiNames.has(fn)
            ? `<a href="./features.html#api-${escapeHtml(fn)}"><code>${escapeHtml(fn)}</code></a>`
            : `<code>${escapeHtml(fn)}</code>`
        )
        .join(", ");
      const cmd = `python examples/workflows/${wf.script} --out-dir ./out/wf-${wf.index}`;
      return `<article class="card">
        <div class="eyebrow">Workflow ${wf.index} &bull; ${escapeHtml(wf.domain)}</div>
        <h3>${escapeHtml(wf.title)}</h3>
        <p class="small">${escapeHtml(wf.summary)}</p>
        <p class="small"><strong>APIs:</strong> ${apis}</p>
        <p class="small"><strong>Outputs:</strong> ${escapeHtml(wf.outputs)}</p>
        <div class="code-wrap">
          <button type="button" class="copy-btn" data-copy-target="#wf-cmd-${wf.index}">Copy</button>
          <pre><code id="wf-cmd-${wf.index}">${escapeHtml(cmd)}</code></pre>
        </div>
      </article>`;
    })
    .join("\n      ");
}

function renderCliTabs(cliTabs) {
  const buttons = cliTabs
    .map(
      (tab, idx) =>
        `<button type="button" class="tab-btn" role="tab" id="tab-cli-${escapeHtml(
          tab.id
        )}" aria-controls="panel-cli-${escapeHtml(tab.id)}" data-tab="${escapeHtml(
          tab.id
        )}" aria-selected="${idx === 0 ? "true" : "false"}">${escapeHtml(tab.label)}</button>`
    )
    .join("\n        ");

  const panels = cliTabs
    .map((tab, idx) => {
      const cmdItems = tab.commands
        .map(
          (item, cmdIdx) => `<div class="mt-sm">
          <p class="small">${escapeHtml(item.desc)}</p>
          <div class="code-wrap">
            <button type="button" class="copy-btn" data-copy-target="#cli-${escapeHtml(tab.id)}-${cmdIdx}">Copy</button>
            <pre><code id="cli-${escapeHtml(tab.id)}-${cmdIdx}">${escapeHtml(item.cmd)}</code></pre>
          </div>
        </div>`
        )
        .join("\n        ");

      return `<div class="tab-panel" role="tabpanel" id="panel-cli-${escapeHtml(
        tab.id
      )}" aria-labelledby="tab-cli-${escapeHtml(tab.id)}" data-tab-panel="${escapeHtml(tab.id)}"${
        idx === 0 ? "" : " hidden"
      }>
        <p class="small muted">${escapeHtml(tab.summary)}</p>
        ${cmdItems}
      </div>`;
    })
    .join("\n      ");

  return `<div class="tab-box" data-tab-group="cli">
      <div class="tab-list" role="tablist" aria-label="CLI command categories">
        ${buttons}
      </div>
      ${panels}
    </div>`;
}

function renderHpcCards(hpcCards) {
  return hpcCards
    .map(
      (card) => `<article class="card">
        <h3>${escapeHtml(card.title)}</h3>
        <p class="small">${renderInlineCodeHtml(card.summary)}</p>
        <div class="code-wrap">
          <button type="button" class="copy-btn" data-copy-target="#${escapeHtml(card.id)}">Copy</button>
          <pre><code id="${escapeHtml(card.id)}">${escapeHtml(card.code)}</code></pre>
        </div>
      </article>`
    )
    .join("\n      ");
}

function renderMigrationSteps(steps) {
  return steps
    .map(
      (step) => `<article class="card">
        <h3>${renderInlineCodeHtml(step.title)}</h3>
        <p class="small">${renderInlineCodeHtml(step.summary)}</p>
        <div class="code-wrap">
          <button type="button" class="copy-btn" data-copy-target="#${escapeHtml(step.id)}">Copy</button>
          <pre><code id="${escapeHtml(step.id)}">${escapeHtml(step.code)}</code></pre>
        </div>
      </article>`
    )
    .join("\n      ");
}

function renderKnownLimitations(items) {
  return items
    .map(
      (item) => `<article class="card">
        <h3>${renderInlineCodeHtml(item.title)}</h3>
        <p class="small">${renderInlineCodeHtml(item.summary)}</p>
      </article>`
    )
    .join("\n      ");
}

function renderFijiMappingRows(rows, apiNames) {
  return rows
    .map((row) => {
      const equivalents = row.fijera
        .map((item) => {
          if (apiNames.has(item)) {
            return `<a href="./features.html#api-${escapeHtml(item)}"><code>${escapeHtml(item)}</code></a>`;
          }
          return `<code>${escapeHtml(item)}</code>`;
        })
        .join(", ");
      return `<tr>
            <td><strong>${escapeHtml(row.fiji)}</strong></td>
            <td>${equivalents}</td>
          </tr>`;
    })
    .join("\n          ");
}

function renderVerificationRows(rows) {
  return rows
    .map(
      (row) => `<tr>
            <td>${renderInlineCodeHtml(row.suite)}</td>
            <td><span class="badge badge-pass">${escapeHtml(row.badge)}</span> ${renderInlineCodeHtml(row.detail)}</td>
            <td><code>${escapeHtml(row.command)}</code></td>
          </tr>`
    )
    .join("\n          ");
}

function renderDesktopFeatures(features) {
  return features
    .map((line) => `<li>${renderInlineCodeHtml(line)}</li>`)
    .join("\n          ");
}

function renderSuiteFilterPills(suites) {
  const categories = [...new Set(suites.map((s) => s.category))];
  const pills = [
    `<button type="button" class="pill-btn is-active" data-suite-filter="all" aria-pressed="true">All (${suites.length})</button>`,
  ];
  for (const cat of categories) {
    const count = suites.filter((s) => s.category === cat).length;
    pills.push(
      `<button type="button" class="pill-btn" data-suite-filter="${escapeHtml(cat)}" aria-pressed="false">${escapeHtml(
        cat
      )} (${count})</button>`
    );
  }
  return pills.join("\n        ");
}

function renderSuiteRows(suites) {
  return suites
    .map(
      (s) => `<tr data-suite-row data-suite-category="${escapeHtml(s.category)}">
            <td><code>${escapeHtml(s.module)}</code></td>
            <td><span class="badge">${escapeHtml(s.category)}</span></td>
            <td>${escapeHtml(s.invariant)}</td>
            <td><code>${escapeHtml(s.bound)}</code></td>
            <td><span class="badge badge-pass">${escapeHtml(s.result)}</span></td>
          </tr>`
    )
    .join("\n          ");
}

function mdFrontmatter({ title, description, version, htmlFile, canonicalUrl }) {
  const lines = [
    "---",
    `title: "${title.replace(/"/g, '\\"')}"`,
    `description: "${description.replace(/"/g, '\\"')}"`,
    `version: "${version}"`,
    `html_page: "./${htmlFile}"`,
  ];
  if (canonicalUrl) {
    lines.push(`canonical_url: "${canonicalUrl}"`);
  }
  lines.push(`llms_index: "./llms.txt"`, `api_index: "./api-index.json"`, "---", "");
  return lines.join("\n");
}

function getSiteOrigin(siteData) {
  return String((siteData.brand && siteData.brand.siteUrl) || "https://fijera.com").replace(
    /\/+$/,
    ""
  );
}

function canonicalUrlForPage(siteOrigin, fileName) {
  if (!fileName || fileName === "404.html") {
    return "";
  }
  if (fileName === "index.html") {
    return `${siteOrigin}/`;
  }
  return `${siteOrigin}/${fileName}`;
}

const AGENT_GUIDANCE_NOTE =
  "> **For AI agents:** Site index in [`./llms.txt`](./llms.txt), single-fetch handbook in [`./llms-full.txt`](./llms-full.txt), full JSON catalog with Python signatures in [`./api-index.json`](./api-index.json).";

function stripFrontmatter(md) {
  return md
    .replace(/^---\n[\s\S]*?\n---\n+/, "")
    .replace(/^> \*\*For AI agents:\*\*[^\n]+\n+/, "");
}

function buildIndexMarkdown(version, siteData, apiData) {
  const siteOrigin = getSiteOrigin(siteData);
  const installMd = siteData.installTabs
    .map(
      (t) =>
        `### ${t.label} (${t.badge})\n\n${t.summary}\n\n\`\`\`bash\n${t.command}\n\`\`\``
    )
    .join("\n\n");

  const surfaceMd = siteData.surfaceTabs
    .map((t) => {
      const lang = t.id === "ijm" ? "bash" : "python";
      return `### ${t.label}\n\n${t.summary}\n\n\`\`\`${lang}\n${t.code}\n\`\`\``;
    })
    .join("\n\n");

  const evidenceMd = [
    "| Metric | Area | Details |",
    "| --- | --- | --- |",
    ...siteData.evidenceHighlights.map(
      (e) => `| ${e.metric} | ${e.label} | ${e.detail} |`
    ),
  ].join("\n");

  const compareMd = [
    "| Tool | Runtime / JVM | When to use it | Interoperability |",
    "| --- | --- | --- | --- |",
    ...siteData.toolComparison.map(
      (r) => `| ${r.tool} | ${r.jvm} | ${r.bestFor} | ${r.interchange} |`
    ),
  ].join("\n");

  return (
    mdFrontmatter({
      title: `Fijera v${version} | ImageJ 1.x in pure Python`,
      description: `Independent pure-Python reimplementation of ImageJ 1.x and ${siteData.census.layerBModules}-module bioimaging library (${apiData.totalEntries} APIs). Runs on NumPy without Java or a display.`,
      version,
      htmlFile: "index.html",
      canonicalUrl: canonicalUrlForPage(siteOrigin, "index.html"),
    }) +
    `${AGENT_GUIDANCE_NOTE}

# Fijera v${version}: ImageJ 1.x, rewritten in pure Python

> Run existing ImageJ 1.x \`.ijm\` macros, \`ij.*\` Python scripts, and ${apiData.totalEntries} cleanroom bioimaging functions (${siteData.census.layerBModules} modules in \`fijera.api\`) directly on NumPy in pure Python. No JVM, \`pyimagej\`, \`scyjava\`, or Bio-Formats required.

- **Status:** Alpha (\`v${version}\`), Python >=3.10
- **Website:** ${siteOrigin}/
- **Quick install:** \`pip install fijera\` (headless, no Qt), \`pip install "fijera[gui]"\` (PySide6-Essentials desktop GUI), or \`pip install fijera-accel\` (optional 0-ULP C11 Layer-A kernels)
- **License:** ${siteData.brand.licenseFull} (\`${siteData.brand.spdx}\`); optional GUI links \`PySide6-Essentials\` under LGPLv3; Leica \`.lif\` (\`readlif\`, GPLv3) is a separate opt-in extra (\`fijera[lif-gpl]\`)
- **Source:** ${siteData.brand.repoUrl}

## Install Modes

${installMd}

## Three Ways to Run the Same Engine

${surfaceMd}

## Verification Snapshot (v${version})

${evidenceMd}

## Tool Comparison

${compareMd}

## Related Pages

- [API & Architecture (${apiData.totalEntries} exports)](./features.md)
- [Cookbook, CLI & Containers](./cookbook.md)
- [Migrating from Fiji & Known Limits](./migration.md)
- [Validation, Desktop & Citation](./validation.md)
- [Machine-readable JSON catalog](./api-index.json)
`
  );
}

function buildFeaturesMarkdown(version, siteData, apiData) {
  const siteOrigin = getSiteOrigin(siteData);
  const archMd = siteData.architectureCards
    .map((c) => `### ${c.title}\n\n${c.summary}`)
    .join("\n\n");

  const accelMd = (siteData.accelerationCards || [])
    .map((c) => `### ${c.title}\n\n${c.summary}`)
    .join("\n\n");

  const domainToc = apiData.domains
    .map((d) => `- [${d.title}](#${d.slug}) (${d.entries.length})`)
    .join("\n");

  const sections = apiData.domains
    .map((d) => {
      const entries = d.entries
        .map((e) => `- \`${e.signature}\`: ${e.summary}`)
        .join("\n");
      return `## ${d.title}\n\n${d.description} (${d.entries.length} exports)\n\n${entries}`;
    })
    .join("\n\n");

  return (
    mdFrontmatter({
      title: `Fijera API & Architecture (${apiData.totalEntries} Exports)`,
      description: `All ${apiData.totalEntries} fijera.api exports across ${apiData.domains.length} domains plus Layer-A, Layer-B, fijera-accel C11, and Macro JIT architecture.`,
      version,
      htmlFile: "features.html",
      canonicalUrl: canonicalUrlForPage(siteOrigin, "features.html"),
    }) +
    `${AGENT_GUIDANCE_NOTE}

# Fijera API & Architecture (v${version})

## Architecture Boundaries

${archMd}

## Native C11 Acceleration & Macro JIT

${accelMd}

## Domain Index (${apiData.domains.length} domains, ${apiData.totalEntries} exports)

${domainToc}

${sections}
`
  );
}

function buildCookbookMarkdown(version, siteData) {
  const siteOrigin = getSiteOrigin(siteData);
  const wfMd = siteData.cookbookWorkflows
    .map(
      (wf) =>
        `### ${wf.index}. ${wf.title} (${wf.domain})\n\n${wf.summary}\n\n- **APIs:** ${wf.apis
          .map((a) => `\`${a}\``)
          .join(", ")}\n- **Outputs:** ${wf.outputs}\n\n\`\`\`bash\npython examples/workflows/${wf.script} --out-dir ./out/wf-${wf.index}\n\`\`\``
    )
    .join("\n\n");

  const cliMd = siteData.cliTabs
    .map((tab) => {
      const cmds = tab.commands
        .map((c) => `- ${c.desc}\n  \`\`\`bash\n  ${c.cmd}\n  \`\`\``)
        .join("\n");
      return `### ${tab.label}\n\n${tab.summary}\n\n${cmds}`;
    })
    .join("\n\n");

  const hpcMd = siteData.hpcCards
    .map((c) => `### ${c.title}\n\n${c.summary}\n\n\`\`\`bash\n${c.code}\n\`\`\``)
    .join("\n\n");

  return (
    mdFrontmatter({
      title: `Fijera Cookbook, CLI & Containers (v${version})`,
      description:
        "Seven offline Python workflow scripts, CLI reference, and Docker, Apptainer, Conda, Snakemake, Nextflow, and Slurm setups.",
      version,
      htmlFile: "cookbook.html",
      canonicalUrl: canonicalUrlForPage(siteOrigin, "cookbook.html"),
    }) +
    `${AGENT_GUIDANCE_NOTE}

# Cookbook, CLI & Containers (v${version})

## 7 Offline Workflow Scripts

Each script in \`examples/workflows/\` generates its own synthetic input and writes results to \`--out-dir\`. Verified by \`tests/test_examples_cookbook.py\`.

${wfMd}

## Command-Line Interface

Use \`fijera\` or \`python -m fijera\`. Pass \`--json\` for machine-readable output or \`--quiet\` during batch runs.

${cliMd}

## Containers, Conda & HPC

${hpcMd}
`
  );
}

function buildMigrationMarkdown(version, siteData) {
  const siteOrigin = getSiteOrigin(siteData);
  const stepsMd = siteData.migrationSteps
    .map((s) => `### ${s.title}\n\n${s.summary}\n\n\`\`\`${s.lang}\n${s.code}\n\`\`\``)
    .join("\n\n");

  const mappingMd = [
    "| Fiji Plugin / Workflow | Layer-B Equivalent (`fijera.api`) |",
    "| --- | --- |",
    ...siteData.fijiMapping.map(
      (r) => `| ${r.fiji} | ${r.fijera.map((x) => `\`${x}\``).join(", ")} |`
    ),
  ].join("\n");

  const limitsMd = siteData.knownLimitations
    .map((item) => `### ${item.title}\n\n${item.summary}`)
    .join("\n\n");

  return (
    mdFrontmatter({
      title: `Migrating from Fiji & Known Limits (v${version})`,
      description:
        "How to move .ijm macros, Bio-Formats calls, and ij.* Python scripts to Fijera, plus Layer-B plugin equivalents and known limits.",
      version,
      htmlFile: "migration.html",
      canonicalUrl: canonicalUrlForPage(siteOrigin, "migration.html"),
    }) +
    `${AGENT_GUIDANCE_NOTE}

# Migrating from Fiji & Known Limits (v${version})

## 4 Migration Steps

${stepsMd}

## Fiji Plugins & Layer-B Equivalents

Fijera does not copy GPL-licensed Fiji plugin source. Layer-B modules are cleanroom Python implementations verified against closed-form analytical ground truths, so outputs will not match Fiji plugins digit for digit.

${mappingMd}

## Known Limitations

${limitsMd}
`
  );
}

function buildValidationMarkdown(version, siteData, citations) {
  const siteOrigin = getSiteOrigin(siteData);
  const verificationMd = [
    "| Verification Suite | Measured Result | Re-run Command |",
    "| --- | --- | --- |",
    ...siteData.verificationSuites.map(
      (r) => `| ${r.suite} | ${r.badge} ${r.detail} | \`${r.command}\` |`
    ),
  ].join("\n");

  const suitesMd = [
    "| Module (`fijera.ext.*`) | Category | Analytical Ground Truth / Invariant | Acceptance Bound | Measured Result |",
    "| --- | --- | --- | --- | --- |",
    ...siteData.layerBSuites.map(
      (s) => `| \`${s.module}\` | ${s.category} | ${s.invariant} | \`${s.bound}\` | ${s.result} |`
    ),
  ].join("\n");

  const desktopMd = siteData.desktopFeatures.map((f) => `- ${f}`).join("\n");

  return (
    mdFrontmatter({
      title: `Fijera Validation, Desktop & Citation (v${version})`,
      description: `Verification results for Fijera v${version}, 21 Layer-B analytical suites, PySide6 desktop GUI, MITNC-1.0 license, and BibTeX/plain-text citations.`,
      version,
      htmlFile: "validation.html",
      canonicalUrl: canonicalUrlForPage(siteOrigin, "validation.html"),
    }) +
    `${AGENT_GUIDANCE_NOTE}

# Validation, Desktop & Citation (v${version})

## Verification Results (v${version} release candidate)

Recorded from the verified \`v${version}\` release candidate: initial closeout \`b9c296c2\`, headless conformance \`b2be2dfd\`, ${siteData.census.layerBModules}-module Layer-B counts, 285/285 \`fijera-accel\` C11 parity tests, ${siteData.census.tier1FastSuites} Tier-1 CI fast suites (${siteData.census.tier1TestModules} modules in \`test\`, ${siteData.census.tier1WithAccelModules} including \`native-accel\`), and blocking \`mypy\` across ${siteData.census.mypySourceFiles} source files.

${verificationMd}

## 21 Layer-B Analytical & Invariant Suites

\`tests/test_layer_b_validation.py\` runs without Qt: 197 passed, 18 skipped in a bare \`.venv\`, and 215 passed, 0 skipped with \`scipy\` and \`scikit-image\`. All ${siteData.census.layerBModules}/${siteData.census.layerBModules} \`fijera.ext\` modules also have separate zero-Qt contract and degenerate-input suites.

${suitesMd}

## Desktop GUI (\`fijera[gui]\`)

${desktopMd}

## Citing Fijera

### BibTeX

\`\`\`bibtex
${citations.bibtex}
\`\`\`

### Plain Text

\`\`\`text
${citations.plainText}
\`\`\`

### QUAREP-LiMi Methods Snippet

\`\`\`python
from fijera import api

methods = api.generate_methods_text(
    steps=[{"name": "segment_nuclei", "params": {"method": "otsu"}}],
    include_packages=True,
)
print(methods)
print(api.format_citation(style="text"))
\`\`\`

## License, Non-Affiliation & Development

- **License:** ${siteData.brand.licenseFull} (\`${siteData.brand.spdx}\`), permissive MIT terms for everyone except Anthropic, PBC. Optional desktop GUI dynamically links \`PySide6-Essentials\` under LGPLv3; standalone builds ship as one-folder bundles so Qt libraries remain replaceable.
- **Non-Affiliation:** Independent project by A. Seeber and contributors; not affiliated with, sponsored by, or endorsed by the ImageJ project (US NIH) or the Fiji project.
- **Development:** Written largely with AI coding agents (Gemini and OpenAI Codex) under human direction, with decisions recorded in ADRs and behavior verified against Fiji 2.14.0 (ImageJ 1.54p) measurements and closed-form analytical tests.
`
  );
}

function buildLlmsTxt(version, siteData, apiData) {
  const siteOrigin = getSiteOrigin(siteData);
  return `# Fijera

> Fijera (v${version}) is a pure-Python reimplementation of ImageJ 1.x on NumPy plus a ${siteData.census.layerBModules}-module cleanroom bioimaging library (${apiData.totalEntries} functions in \`fijera.api\`). Run \`.ijm\` macros, \`ij.*\` scripts, and Python bioimaging workflows with no Java, JVM, \`pyimagej\`, \`scyjava\`, or Bio-Formats.

- **Version:** \`${version}\` (Alpha), Python \`>=3.10\`
- **Website:** ${siteOrigin}/
- **Install (headless):** \`pip install fijera\` (includes built-in transparent Macro JIT; disable with \`FIJERA_NO_MACRO_JIT=1\`)
- **Install (desktop GUI):** \`pip install "fijera[gui]"\`
- **Install (optional C11 accelerator):** \`pip install fijera-accel\` (\`0.2.0\`, \`API_VERSION = 2\`, 22 0-ULP Layer-A kernels; disable with \`FIJERA_NO_ACCEL=1\`; inspect with \`fijera --info --json\`)
- **Install (Leica .lif GPLv3 opt-in):** \`pip install "fijera[lif-gpl]"\` (separate from \`[formats]\` and \`[all]\`)
- **Source:** ${siteData.brand.repoUrl}
- **License:** ${siteData.brand.licenseFull} (\`${siteData.brand.spdx}\`); see \`robots.txt\` for crawler policy.
- **Content Negotiation:** HTML routes support \`Accept: text/markdown\` with \`Vary: Accept\`, \`X-Markdown-Tokens\`, and RFC 8288 \`Link\` headers, or you can fetch any sibling \`.md\` URL directly.

## Documentation Pages (Clean Markdown)

- [Home & Install](./index.md): Quickstart, ${siteData.installTabs.length} install modes (including \`fijera-accel\` and \`lif-gpl\`), code surfaces (\`.ijm\`, \`ij.*\`, \`fijera.api\`), verification snapshot, and tool comparison.
- [API & Architecture (${apiData.totalEntries} exports)](./features.md): Layer-A/Layer-B import boundary, \`fijera-accel\` C11 and Macro JIT architecture, and complete signatures + summaries for all ${apiData.totalEntries} functions across ${apiData.domains.length} domains.
- [Cookbook, CLI & Containers](./cookbook.md): 7 offline workflow scripts, full \`fijera\` CLI reference, and Docker, Apptainer, Conda, Snakemake, Nextflow, and Slurm recipes.
- [Migrating from Fiji & Known Limits](./migration.md): \`--doctor\` linting, replacing Bio-Formats calls, Fiji-to-Layer-B plugin equivalents, CPU/accelerator/Macro JIT scope, and explicit \`NotTranscribed\` boundaries.
- [Validation, Desktop & Citation](./validation.md): Verified v${version} test results (including 285/285 \`fijera-accel\` C11 parity and ${siteData.census.tier1FastSuites} Tier-1 CI suites), 21 Layer-B analytical suites, PySide6 GUI summary, BibTeX/plain-text citations, and license terms.

## Single-Fetch & Structured Machine Endpoints

- [Complete Documentation Bundle](./llms-full.txt): All five documentation pages combined into one Markdown file for single-request context loading.
- [Machine-Readable JSON Index](./api-index.json): Structured JSON catalog of metadata, install extras, acceleration metadata, CLI commands, cookbook workflows, Fiji mappings, 21 validation modules, and all ${apiData.totalEntries} \`fijera.api\` exports with full Python signatures and descriptions.
`;
}

function buildLlmsFullTxt(version, siteData, mdPages, apiData) {
  const archMd = siteData.architectureCards
    .map((c) => `### ${c.title}\n\n${c.summary}`)
    .join("\n\n");
  const accelMd = (siteData.accelerationCards || [])
    .map((c) => `### ${c.title}\n\n${c.summary}`)
    .join("\n\n");

  const parts = [
    `# Fijera v${version}: Complete Documentation Bundle`,
    "",
    `> Single-fetch Markdown compilation of the Fijera website. Generated from the same source files as the HTML pages. Full Python signatures for all ${apiData.totalEntries} exports are in \`./features.md\` and \`./api-index.json\`.`,
    "",
  ];
  for (const [fileName, content] of mdPages) {
    parts.push(`<!-- Page: ${fileName} -->`);
    parts.push("");
    if (fileName === "features.md") {
      // Compact domain-grouped index of all exports for token efficiency;
      // full parameter signatures live in ./features.md and ./api-index.json.
      parts.push(`# Fijera API & Architecture (v${version})`);
      parts.push("");
      parts.push(archMd);
      parts.push("");
      parts.push("## Native C11 Acceleration & Macro JIT");
      parts.push("");
      parts.push(accelMd);
      parts.push("");
      parts.push(
        `## All ${apiData.totalEntries} \`fijera.api\` Exports by Domain (full signatures in \`./features.md\` & \`./api-index.json\`)`
      );
      parts.push("");
      for (const d of apiData.domains) {
        parts.push(
          `### ${d.title} (${d.entries.length})\n${d.description}\nExports: ${d.entries
            .map((e) => `\`${e.name}\``)
            .join(", ")}`
        );
        parts.push("");
      }
    } else {
      parts.push(stripFrontmatter(content).trim());
      parts.push("");
    }
    parts.push("---");
    parts.push("");
  }
  return parts.join("\n").replace(/\n---\n\n$/, "\n");
}

function buildApiIndexJson(version, siteData, apiData, citations) {
  const siteOrigin = getSiteOrigin(siteData);
  return JSON.stringify({
    schema: "fijera.site-index/v1",
    name: siteData.brand.name,
    site_url: siteOrigin,
    version,
    tagline: siteData.brand.tagline,
    python_requires: siteData.brand.pythonRequires || ">=3.10",
    license: siteData.brand.spdx,
    repository: siteData.brand.repoUrl,
    census: siteData.census,
    acceleration: {
      package: "fijera-accel",
      version: "0.2.0",
      api_version: 2,
      capabilities: ["bicubic_nan_tie", "checked_bounds", "outliers_f32"],
      kernel_count: 22,
      layer_a_module_count: 13,
      parity_tests: "285 / 285",
      env_disable_native: "FIJERA_NO_ACCEL=1",
      env_disable_macro_jit: "FIJERA_NO_MACRO_JIT=1",
      diagnostics_command: "fijera --info --json",
    },
    endpoints: {
      llms_txt: "./llms.txt",
      llms_full_txt: "./llms-full.txt",
      pages: [
        { html: "./index.html", markdown: "./index.md", title: "Home" },
        { html: "./features.html", markdown: "./features.md", title: "API & Architecture" },
        { html: "./cookbook.html", markdown: "./cookbook.md", title: "Cookbook, CLI & Containers" },
        { html: "./migration.html", markdown: "./migration.md", title: "Migrating from Fiji & Known Limits" },
        { html: "./validation.html", markdown: "./validation.md", title: "Validation, Desktop & Citation" },
      ],
    },
    install_modes: siteData.installTabs.map((t) => ({
      id: t.id,
      label: t.label,
      badge: t.badge,
      command: t.command,
    })),
    cli_groups: siteData.cliTabs.map((t) => ({
      id: t.id,
      label: t.label,
      commands: t.commands,
    })),
    cookbook_workflows: siteData.cookbookWorkflows.map((w) => ({
      index: w.index,
      script: `examples/workflows/${w.script}`,
      title: w.title,
      domain: w.domain,
      apis: w.apis,
      outputs: w.outputs,
    })),
    fiji_mapping: siteData.fijiMapping,
    validation_suites_count: siteData.layerBSuites.length,
    validation_modules: siteData.layerBSuites.map((s) => s.module),
    citation: {
      plain_text: citations.plainText,
      bibtex: citations.bibtex,
    },
    domain_count: apiData.domains.length,
    api_count: apiData.totalEntries,
    anchor_prefix: "#api-",
    domains: apiData.domains.map((d) => ({
      slug: d.slug,
      title: d.title,
      count: d.entries.length,
      exports: d.entries.map((e) => ({
        name: e.name,
        sig: e.signature,
        desc: e.summary,
      })),
    })),
  });
}

function buildSitemapXml(siteOrigin, pages, lastmod) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(lastmod)) {
    throw new Error(`CITATION.cff date-released must be YYYY-MM-DD for sitemap.xml, got "${lastmod}"`);
  }
  const urls = pages
    .map((page) => canonicalUrlForPage(siteOrigin, page.file))
    .filter(Boolean)
    .map(
      (loc) =>
        `  <url>\n    <loc>${escapeHtml(loc)}</loc>\n    <lastmod>${lastmod}</lastmod>\n  </url>`
    )
    .join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls}
</urlset>
`;
}

function buildJsonLdForPage(page, version, siteData, apiData) {
  const siteOrigin = getSiteOrigin(siteData);
  const homeUrl = `${siteOrigin}/`;
  const pageUrl = canonicalUrlForPage(siteOrigin, page.file);
  const softwareNode = {
    "@type": "SoftwareApplication",
    name: "Fijera",
    url: homeUrl,
    softwareVersion: version,
    applicationCategory: "ScientificApplication",
    operatingSystem: "Windows, macOS, Linux",
    programmingLanguage: "Python",
    softwareRequirements: "Python >=3.10",
    description:
      `Independent pure-Python reimplementation of ImageJ 1.x on NumPy plus ${siteData.census.layerBModules} cleanroom bioimaging modules (${apiData.totalEntries} functions in fijera.api) with no JVM.`,
    license: "https://github.com/aseeber/Fijera/blob/main/LICENSE",
    codeRepository: siteData.brand.repoUrl,
    author: {
      "@type": "Person",
      name: siteData.brand.author,
    },
    isAccessibleForFree: true,
  };

  if (page.file === "index.html") {
    return serializeJsonLd({
      "@context": "https://schema.org",
      "@graph": [
        {
          "@type": "WebSite",
          name: "Fijera",
          url: homeUrl,
          description: page.description,
        },
        softwareNode,
      ],
    });
  }

  if (page.file === "404.html") {
    return serializeJsonLd({
      "@context": "https://schema.org",
      "@type": "WebPage",
      name: page.title,
      description: page.description,
    });
  }

  return serializeJsonLd({
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "TechArticle",
        headline: page.title,
        description: page.description,
        url: pageUrl,
        about: {
          "@type": "SoftwareApplication",
          name: "Fijera",
          url: homeUrl,
          softwareVersion: version,
        },
        author: {
          "@type": "Person",
          name: siteData.brand.author,
        },
      },
      {
        "@type": "BreadcrumbList",
        itemListElement: [
          {
            "@type": "ListItem",
            position: 1,
            name: "Home",
            item: homeUrl,
          },
          {
            "@type": "ListItem",
            position: 2,
            name: page.breadcrumb || page.title,
            item: pageUrl,
          },
        ],
      },
    ],
  });
}

function applyTemplate(template, replacements) {
  let out = template;
  for (const [key, value] of Object.entries(replacements)) {
    out = out.split(`{{${key}}}`).join(String(value));
  }
  const unresolved = out.match(/\{\{[A-Z0-9_]+\}\}/g);
  if (unresolved) {
    throw new Error(`Unresolved template placeholders: ${unresolved.join(", ")}`);
  }
  return out;
}

function walkFiles(dir) {
  const results = [];
  if (!fs.existsSync(dir)) return results;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...walkFiles(full));
    } else if (entry.isFile()) {
      results.push(full);
    }
  }
  return results;
}

function main() {
  const pyprojectText = fs.readFileSync(path.join(REPO_ROOT, "pyproject.toml"), "utf8");
  const cffText = fs.readFileSync(path.join(REPO_ROOT, "CITATION.cff"), "utf8");
  const apiRefText = fs.readFileSync(path.join(REPO_ROOT, "docs", "api-reference.md"), "utf8");
  const robotsPath = path.join(REPO_ROOT, "docs", "robots.txt");
  if (!fs.existsSync(robotsPath)) {
    throw new Error("Missing docs/robots.txt");
  }

  const version = parsePyprojectVersion(pyprojectText);
  const citations = parseCitationCff(cffText, version);
  const apiData = parseApiReference(apiRefText);
  const apiNames = new Set(
    apiData.domains.flatMap((domain) => domain.entries.map((entry) => entry.name))
  );
  const siteData = JSON.parse(fs.readFileSync(path.join(SRC_DIR, "data", "site-data.json"), "utf8"));
  const layoutTemplate = fs.readFileSync(path.join(SRC_DIR, "partials", "layout.html"), "utf8");

  for (const imgName of EXPECTED_IMAGES) {
    const imgSrc = path.join(DOCS_IMAGES_DIR, imgName);
    if (!fs.existsSync(imgSrc)) {
      throw new Error(`Missing canonical image asset in docs/images/: ${imgName}`);
    }
  }

  fs.rmSync(DIST_DIR, { recursive: true, force: true });
  fs.mkdirSync(DIST_DIR, { recursive: true });

  // Copy static assets directly from canonical docs/images/ (single source of truth)
  const distImagesDir = path.join(DIST_DIR, "assets", "images");
  fs.mkdirSync(distImagesDir, { recursive: true });
  for (const imgName of EXPECTED_IMAGES) {
    const srcFile = path.join(DOCS_IMAGES_DIR, imgName);
    const dstFile = path.join(distImagesDir, imgName);
    fs.copyFileSync(srcFile, dstFile);
  }

  writeUtf8Lf(
    path.join(DIST_DIR, "styles", "main.css"),
    fs.readFileSync(path.join(SRC_DIR, "styles", "main.css"), "utf8")
  );
  writeUtf8Lf(
    path.join(DIST_DIR, "js", "app.js"),
    fs.readFileSync(path.join(SRC_DIR, "js", "app.js"), "utf8")
  );
  writeUtf8Lf(path.join(DIST_DIR, "robots.txt"), fs.readFileSync(robotsPath, "utf8"));

  // Generate clean Markdown mirrors, llms.txt, llms-full.txt, and api-index.json
  const mdPages = [
    ["index.md", buildIndexMarkdown(version, siteData, apiData)],
    ["features.md", buildFeaturesMarkdown(version, siteData, apiData)],
    ["cookbook.md", buildCookbookMarkdown(version, siteData)],
    ["migration.md", buildMigrationMarkdown(version, siteData)],
    ["validation.md", buildValidationMarkdown(version, siteData, citations)],
  ];
  for (const [mdFile, mdContent] of mdPages) {
    writeUtf8Lf(path.join(DIST_DIR, mdFile), mdContent);
  }
  writeUtf8Lf(path.join(DIST_DIR, "llms.txt"), buildLlmsTxt(version, siteData, apiData));
  writeUtf8Lf(
    path.join(DIST_DIR, "llms-full.txt"),
    buildLlmsFullTxt(version, siteData, mdPages, apiData)
  );
  writeUtf8Lf(
    path.join(DIST_DIR, "api-index.json"),
    buildApiIndexJson(version, siteData, apiData, citations) + "\n"
  );

  const pages = [
    {
      file: "index.html",
      mdFile: "index.md",
      nav: "NAV_INDEX",
      breadcrumb: "Home",
      title: `Fijera v${version} | ImageJ 1.x in pure Python`,
      description:
        `Independent pure-Python reimplementation of ImageJ 1.x and ${siteData.census.layerBModules}-module bioimaging library (${apiData.totalEntries} APIs). Runs on NumPy without Java or a display.`,
      replacements: {
        VERSION: version,
        API_TOTAL_COUNT: apiData.totalEntries,
        INSTALL_TABS: renderInstallTabs(siteData.installTabs),
        SURFACE_TABS: renderSurfaceTabs(siteData.surfaceTabs),
        EVIDENCE_CARDS: renderEvidenceCards(siteData.evidenceHighlights),
        COMPARISON_ROWS: renderComparisonRows(siteData.toolComparison),
      },
    },
    {
      file: "features.html",
      mdFile: "features.md",
      nav: "NAV_FEATURES",
      breadcrumb: "API & Architecture",
      title: `API & Architecture (${apiData.totalEntries} Exports) | Fijera v${version}`,
      description:
        `Reference for all ${apiData.totalEntries} fijera.api functions across ${apiData.domains.length} domains, plus Layer-A ImageJ 1.54p and cleanroom Layer-B architecture.`,
      replacements: {
        VERSION: version,
        API_TOTAL_COUNT: apiData.totalEntries,
        API_DOMAIN_COUNT: apiData.domains.length,
        ARCHITECTURE_CARDS: renderArchitectureCards(siteData.architectureCards),
        ACCELERATION_CARDS: renderArchitectureCards(siteData.accelerationCards || []),
        API_DOMAIN_PILLS: renderApiDomainPills(apiData.domains, apiData.totalEntries),
        API_SECTIONS: renderApiSections(apiData.domains),
      },
    },
    {
      file: "cookbook.html",
      mdFile: "cookbook.md",
      nav: "NAV_COOKBOOK",
      breadcrumb: "Cookbook, CLI & Containers",
      title: `Cookbook, CLI & Containers | Fijera v${version}`,
      description:
        "Seven offline Python workflow scripts, CLI command reference, and Docker, Apptainer, Conda, Snakemake, Nextflow, and Slurm setups.",
      replacements: {
        VERSION: version,
        API_TOTAL_COUNT: apiData.totalEntries,
        COOKBOOK_CARDS: renderCookbookCards(siteData.cookbookWorkflows, apiNames),
        CLI_TABS: renderCliTabs(siteData.cliTabs),
        HPC_CARDS: renderHpcCards(siteData.hpcCards),
      },
    },
    {
      file: "migration.html",
      mdFile: "migration.md",
      nav: "NAV_MIGRATION",
      breadcrumb: "Migrating from Fiji & Known Limits",
      title: `Migrating from Fiji & Scope | Fijera v${version}`,
      description:
        "How to move .ijm macros, Bio-Formats calls, and ij.* Python scripts to Fijera, plus Layer-B equivalents for common Fiji plugins and current NotTranscribed boundaries.",
      replacements: {
        VERSION: version,
        API_TOTAL_COUNT: apiData.totalEntries,
        MIGRATION_STEPS: renderMigrationSteps(siteData.migrationSteps),
        FIJI_MAPPING_ROWS: renderFijiMappingRows(siteData.fijiMapping, apiNames),
        KNOWN_LIMITATIONS: renderKnownLimitations(siteData.knownLimitations),
      },
    },
    {
      file: "validation.html",
      mdFile: "validation.md",
      nav: "NAV_VALIDATION",
      breadcrumb: "Validation, Desktop & Citation",
      title: `Validation, Desktop & Citation | Fijera v${version}`,
      description:
        `Verification results for Fijera v${version}, 21 Layer-B analytical test suites, PySide6 desktop details, MITNC-1.0 license terms, and citation formats.`,
      replacements: {
        VERSION: version,
        API_TOTAL_COUNT: apiData.totalEntries,
        VERIFICATION_ROWS: renderVerificationRows(siteData.verificationSuites),
        SUITE_FILTER_PILLS: renderSuiteFilterPills(siteData.layerBSuites),
        SUITE_ROWS: renderSuiteRows(siteData.layerBSuites),
        SUITE_COUNT: siteData.layerBSuites.length,
        DESKTOP_FEATURES: renderDesktopFeatures(siteData.desktopFeatures),
        CITE_BIBTEX: escapeHtml(citations.bibtex),
        CITE_TEXT: escapeHtml(citations.plainText),
      },
    },
    {
      file: "404.html",
      mdFile: "",
      nav: "",
      breadcrumb: "Not Found",
      title: `Page Not Found | Fijera v${version}`,
      description: "The requested Fijera page was not found.",
      replacements: {
        VERSION: version,
        API_TOTAL_COUNT: apiData.totalEntries,
      },
    },
  ];

  const siteOrigin = getSiteOrigin(siteData);
  const ogImageUrl = `${siteOrigin}/assets/images/social-preview.png`;

  for (const page of pages) {
    const rawPage = fs.readFileSync(path.join(SRC_DIR, "pages", page.file), "utf8");
    const contentHtml = applyTemplate(rawPage, page.replacements);
    const canonicalUrl = canonicalUrlForPage(siteOrigin, page.file);
    const canonicalHeadLink = canonicalUrl
      ? `<link rel="canonical" href="${escapeHtml(canonicalUrl)}">`
      : "";
    const ogUrlMeta = canonicalUrl
      ? `<meta property="og:url" content="${escapeHtml(canonicalUrl)}">`
      : "";
    const mdHeadLink = page.mdFile
      ? `<link rel="alternate" type="text/markdown" href="./${page.mdFile}" title="Markdown version of this page">`
      : "";
    const footerMdItem = page.mdFile
      ? `<li><a href="./${page.mdFile}">This page as Markdown</a></li>`
      : "";
    const fullHtml = applyTemplate(layoutTemplate, {
      TITLE: escapeHtml(page.title),
      DESCRIPTION: escapeHtml(page.description),
      CANONICAL_HEAD_LINK: canonicalHeadLink,
      OG_URL_META: ogUrlMeta,
      OG_IMAGE_URL: escapeHtml(ogImageUrl),
      VERSION: version,
      API_TOTAL_COUNT: apiData.totalEntries,
      MD_HEAD_LINK: mdHeadLink,
      FOOTER_MD_ITEM: footerMdItem,
      JSON_LD: buildJsonLdForPage(page, version, siteData, apiData),
      NAV_INDEX: page.nav === "NAV_INDEX" ? ' aria-current="page"' : "",
      NAV_FEATURES: page.nav === "NAV_FEATURES" ? ' aria-current="page"' : "",
      NAV_COOKBOOK: page.nav === "NAV_COOKBOOK" ? ' aria-current="page"' : "",
      NAV_MIGRATION: page.nav === "NAV_MIGRATION" ? ' aria-current="page"' : "",
      NAV_VALIDATION: page.nav === "NAV_VALIDATION" ? ' aria-current="page"' : "",
      CONTENT: contentHtml,
    });
    for (const m of fullHtml.matchAll(/href="(?:\.\/features\.html)?#api-([^"]+)"/g)) {
      const targetName = m[1];
      if (targetName !== "explorer" && !apiNames.has(targetName)) {
        throw new Error(`Broken #api-${targetName} link generated in ${page.file}`);
      }
    }
    writeUtf8Lf(path.join(DIST_DIR, page.file), fullHtml);
  }

  writeUtf8Lf(
    path.join(DIST_DIR, "sitemap.xml"),
    buildSitemapXml(siteOrigin, pages, citations.dateReleased)
  );

  // Verify zero legacy brand references leaked into website/dist/ (both text and binary).
  for (const distFile of walkFiles(DIST_DIR)) {
    const raw = fs.readFileSync(distFile).toString("latin1");
    if (LEGACY_BRAND_RE.test(raw)) {
      throw new Error(
        `Legacy brand reference leaked into ${path.relative(WEBSITE_DIR, distFile)}`
      );
    }
  }

  console.log(
    `Built Fijera v${version} static website into ${DIST_DIR} (${pages.length} HTML pages, ${mdPages.length} Markdown mirrors, llms.txt, llms-full.txt, api-index.json, ${apiData.domains.length} API domains, ${apiData.totalEntries} API exports, ${EXPECTED_IMAGES.length} images).`
  );
}

main();
