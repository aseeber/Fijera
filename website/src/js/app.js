(function () {
  "use strict";

  var THEME_KEY = "fijera-theme";
  var copyTimers = typeof WeakMap === "function" ? new WeakMap() : null;
  var mdBtnPending = typeof WeakMap === "function" ? new WeakMap() : null;
  var statusTimer = null;
  var mdCache = Object.create(null);
  var mdInFlight = Object.create(null);
  var apiIndexPromise = null;

  function safeGetStorage(key) {
    try {
      return window.localStorage ? window.localStorage.getItem(key) : null;
    } catch (_err) {
      return null;
    }
  }

  function safeSetStorage(key, value) {
    try {
      if (window.localStorage) {
        window.localStorage.setItem(key, value);
      }
    } catch (_err) {
      // Ignore storage errors in restricted or headless contexts.
    }
  }

  function announceStatus(message) {
    var liveEl = document.querySelector("[data-copy-status]");
    if (liveEl) {
      if (statusTimer !== null) {
        window.clearTimeout(statusTimer);
      }
      liveEl.textContent = "";
      statusTimer = window.setTimeout(function () {
        liveEl.textContent = message;
        statusTimer = null;
      }, 10);
    }
  }

  function copyString(text) {
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        return Promise.resolve(navigator.clipboard.writeText(text)).then(
          function () {
            return true;
          },
          function () {
            return fallbackCopy(text);
          }
        );
      }
    } catch (_err) {
      // Fall through to execCommand fallback.
    }
    return Promise.resolve(fallbackCopy(text));
  }

  function fallbackCopy(text) {
    var prevFocus = document.activeElement;
    var ta = null;
    try {
      ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.setAttribute("aria-hidden", "true");
      ta.style.position = "fixed";
      ta.style.top = "0";
      ta.style.left = "-9999px";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      return Boolean(ok);
    } catch (_err) {
      return false;
    } finally {
      if (ta && ta.parentNode) {
        ta.parentNode.removeChild(ta);
      }
      if (prevFocus && prevFocus !== document.body && typeof prevFocus.focus === "function") {
        try {
          prevFocus.focus({ preventScroll: true });
        } catch (_err) {
          try {
            prevFocus.focus();
          } catch (_err2) {
            // Ignore focus restoration failure on detached elements.
          }
        }
      }
    }
  }

  function flashButtonLabel(btn, label) {
    var original = btn.getAttribute("data-copy-label") || btn.textContent;
    btn.setAttribute("data-copy-label", original);
    btn.textContent = label;
    announceStatus(label);

    if (copyTimers && copyTimers.has(btn)) {
      window.clearTimeout(copyTimers.get(btn));
    }
    var timerId = window.setTimeout(function () {
      btn.textContent = original;
      if (copyTimers) {
        copyTimers.delete(btn);
      }
    }, 1500);
    if (copyTimers) {
      copyTimers.set(btn, timerId);
    }
  }

  function normalizeSearchText(str) {
    return String(str || "")
      .toLowerCase()
      .replace(/[_\-./]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function applyTheme(mode) {
    var normalized = mode === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = normalized;

    var wordmark = document.querySelector("[data-brand-wordmark]");
    if (wordmark) {
      var darkSrc = wordmark.getAttribute("data-dark-src") || "./assets/images/logo-wordmark-dark.svg";
      var lightSrc = wordmark.getAttribute("data-light-src") || "./assets/images/logo-wordmark-light.svg";
      wordmark.setAttribute("src", normalized === "light" ? lightSrc : darkSrc);
    }

    var toggles = document.querySelectorAll("[data-theme-toggle]");
    for (var i = 0; i < toggles.length; i += 1) {
      var btn = toggles[i];
      btn.setAttribute("aria-pressed", normalized === "light" ? "true" : "false");
      btn.textContent = normalized === "light" ? "Theme: Light" : "Theme: Dark";
    }
  }

  function initTheme() {
    var saved = safeGetStorage(THEME_KEY);
    var initial = saved === "light" || saved === "dark" ? saved : "dark";
    applyTheme(initial);

    var toggles = document.querySelectorAll("[data-theme-toggle]");
    for (var i = 0; i < toggles.length; i += 1) {
      toggles[i].addEventListener("click", function () {
        var current = document.documentElement.dataset.theme === "light" ? "light" : "dark";
        var next = current === "dark" ? "light" : "dark";
        applyTheme(next);
        safeSetStorage(THEME_KEY, next);
      });
    }
  }

  function initMobileNav() {
    var btn = document.querySelector("[data-nav-toggle]");
    var nav = document.querySelector("[data-site-nav]");
    if (!btn || !nav) {
      return;
    }

    function closeNav() {
      if (nav.classList.contains("is-open")) {
        nav.classList.remove("is-open");
        btn.setAttribute("aria-expanded", "false");
      }
    }

    btn.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        closeNav();
      }
    });

    document.addEventListener("click", function (event) {
      if (!nav.classList.contains("is-open")) {
        return;
      }
      if (!nav.contains(event.target) && !btn.contains(event.target)) {
        closeNav();
      }
    });
  }

  function initTabGroups() {
    var groups = document.querySelectorAll("[data-tab-group]");
    for (var g = 0; g < groups.length; g += 1) {
      (function (group) {
        var tabs = group.querySelectorAll("[data-tab]");
        var panels = group.querySelectorAll("[data-tab-panel]");

        function activate(tabId) {
          for (var i = 0; i < tabs.length; i += 1) {
            var active = tabs[i].getAttribute("data-tab") === tabId;
            tabs[i].setAttribute("aria-selected", active ? "true" : "false");
            tabs[i].tabIndex = active ? 0 : -1;
          }
          for (var j = 0; j < panels.length; j += 1) {
            var match = panels[j].getAttribute("data-tab-panel") === tabId;
            if (match) {
              panels[j].removeAttribute("hidden");
            } else {
              panels[j].setAttribute("hidden", "");
            }
          }
        }

        for (var k = 0; k < tabs.length; k += 1) {
          tabs[k].tabIndex = tabs[k].getAttribute("aria-selected") === "true" ? 0 : -1;
          tabs[k].addEventListener("click", function () {
            activate(this.getAttribute("data-tab"));
          });
          tabs[k].addEventListener("keydown", function (event) {
            var idx = Array.prototype.indexOf.call(tabs, this);
            if (idx < 0 || tabs.length === 0) {
              return;
            }
            var nextIdx = null;
            if (event.key === "ArrowRight") {
              nextIdx = (idx + 1) % tabs.length;
            } else if (event.key === "ArrowLeft") {
              nextIdx = (idx - 1 + tabs.length) % tabs.length;
            } else if (event.key === "Home") {
              nextIdx = 0;
            } else if (event.key === "End") {
              nextIdx = tabs.length - 1;
            }
            if (nextIdx !== null) {
              event.preventDefault();
              var nextTab = tabs[nextIdx];
              activate(nextTab.getAttribute("data-tab"));
              nextTab.focus();
            }
          });
        }
      })(groups[g]);
    }
  }

  function initCopyButtons() {
    var buttons = document.querySelectorAll("[data-copy-text], [data-copy-target]");
    for (var i = 0; i < buttons.length; i += 1) {
      buttons[i].addEventListener("click", function () {
        var btn = this;
        var text = btn.getAttribute("data-copy-text");
        if (!text) {
          var targetSel = btn.getAttribute("data-copy-target");
          var target = targetSel ? document.querySelector(targetSel) : null;
          text = target ? target.textContent || "" : "";
        }
        copyString(text).then(function (ok) {
          flashButtonLabel(btn, ok ? "Copied" : "Copy failed");
        });
      });
    }
  }

  function loadMarkdownCached(mdPath) {
    if (!mdPath) {
      return Promise.reject(new Error("missing markdown path"));
    }
    if (typeof mdCache[mdPath] === "string") {
      return Promise.resolve(mdCache[mdPath]);
    }
    if (mdInFlight[mdPath]) {
      return mdInFlight[mdPath];
    }
    if (typeof window.fetch !== "function") {
      return Promise.reject(new Error("fetch unavailable"));
    }
    var fetchPromise;
    try {
      fetchPromise = window.fetch(mdPath);
    } catch (err) {
      return Promise.reject(err);
    }
    var pending = Promise.resolve(fetchPromise)
      .then(function (res) {
        if (!res || !res.ok) {
          throw new Error("HTTP " + (res ? res.status : "unknown"));
        }
        return res.text();
      })
      .then(
        function (mdText) {
          mdCache[mdPath] = mdText;
          delete mdInFlight[mdPath];
          return mdText;
        },
        function (err) {
          delete mdInFlight[mdPath];
          throw err;
        }
      );
    mdInFlight[mdPath] = pending;
    return pending;
  }

  function initMarkdownCopy() {
    var buttons = document.querySelectorAll("[data-md-src]");
    for (var i = 0; i < buttons.length; i += 1) {
      (function (btn) {
        var mdPath = btn.getAttribute("data-md-src");
        var warm = function () {
          if (mdPath && typeof mdCache[mdPath] !== "string" && !mdInFlight[mdPath]) {
            loadMarkdownCached(mdPath).catch(function () {
              // Ignore prefetch errors; click handler surfaces failures.
            });
          }
        };
        btn.addEventListener("pointerenter", warm, { once: true });
        btn.addEventListener("focus", warm, { once: true });

        btn.addEventListener("click", function () {
          if (mdPath && typeof mdCache[mdPath] === "string") {
            copyString(mdCache[mdPath]).then(function (ok) {
              flashButtonLabel(btn, ok ? "Copied Markdown" : "Copy failed");
            });
            return;
          }
          if (mdBtnPending && mdBtnPending.get(btn)) {
            return;
          }
          if (mdBtnPending) {
            mdBtnPending.set(btn, true);
          }
          loadMarkdownCached(mdPath)
            .then(function (mdText) {
              return copyString(mdText);
            })
            .then(function (ok) {
              if (mdBtnPending) {
                mdBtnPending.delete(btn);
              }
              flashButtonLabel(btn, ok ? "Copied Markdown" : "Copy failed");
            })
            .catch(function () {
              if (mdBtnPending) {
                mdBtnPending.delete(btn);
              }
              flashButtonLabel(btn, "Copy failed");
            });
        });
      })(buttons[i]);
    }
  }

  function initApiCopy() {
    var catalog = document.querySelector(".api-catalog");
    if (!catalog) {
      return;
    }
    catalog.addEventListener("click", function (event) {
      var target = event.target && event.target.closest ? event.target.closest("[data-copy-sig]") : null;
      if (!target) {
        return;
      }
      var entry = target.closest("[data-api-entry]");
      var sigEl = entry ? entry.querySelector("pre code") : null;
      var text = sigEl ? sigEl.textContent || "" : "";
      if (!text) {
        return;
      }
      copyString(text).then(function (ok) {
        flashButtonLabel(target, ok ? "Copied" : "Copy failed");
      });
    });
  }

  function initApiExplorer() {
    var searchInput = document.querySelector("[data-api-search]");
    var countEl = document.querySelector("[data-api-count]");
    var filterBtns = document.querySelectorAll("[data-api-domain]");
    var sections = document.querySelectorAll("[data-api-section]");
    var entries = document.querySelectorAll("[data-api-entry]");
    var emptyEl = document.querySelector("[data-api-empty]");
    var resetBtn = document.querySelector("[data-api-reset]");

    if (!searchInput && filterBtns.length === 0 && entries.length === 0) {
      return;
    }

    var activeDomain = "all";
    var totalEntries = entries.length;

    // Pre-build normalized search index in memory so HTML stays lean for humans and agents.
    var sectionIndex = [];
    for (var s = 0; s < sections.length; s += 1) {
      var section = sections[s];
      var sectionSlug = section.getAttribute("data-api-section") || "";
      var headEl = section.querySelector("h3");
      var domainLabel = headEl ? headEl.textContent || "" : "";
      var sectionEntries = section.querySelectorAll("[data-api-entry]");
      var indexedEntries = [];
      for (var e = 0; e < sectionEntries.length; e += 1) {
        var entry = sectionEntries[e];
        var entryName = entry.getAttribute("data-api-entry") || "";
        var sigEl = entry.querySelector("pre code");
        var descEl = entry.querySelector("p");
        var rawText = [
          entryName,
          sigEl ? sigEl.textContent || "" : "",
          descEl ? descEl.textContent || "" : "",
          domainLabel,
        ].join(" ");
        indexedEntries.push({
          el: entry,
          raw: rawText.toLowerCase(),
          norm: normalizeSearchText(rawText),
        });
      }
      sectionIndex.push({
        el: section,
        slug: sectionSlug,
        entries: indexedEntries,
      });
    }

    function matchesQuery(item, rawQuery, tokens) {
      if (!rawQuery) {
        return true;
      }
      if (item.raw.indexOf(rawQuery) !== -1) {
        return true;
      }
      for (var t = 0; t < tokens.length; t += 1) {
        if (item.norm.indexOf(tokens[t]) === -1 && item.raw.indexOf(tokens[t]) === -1) {
          return false;
        }
      }
      return tokens.length > 0;
    }

    function updateFilter() {
      var rawQuery = searchInput ? String(searchInput.value || "").trim().toLowerCase() : "";
      var normQuery = normalizeSearchText(rawQuery);
      var tokens = normQuery ? normQuery.split(" ") : [];
      var visibleCount = 0;

      for (var i = 0; i < sectionIndex.length; i += 1) {
        var sec = sectionIndex[i];
        var domainMatch = activeDomain === "all" || activeDomain === sec.slug;
        var sectionVisible = 0;

        for (var j = 0; j < sec.entries.length; j += 1) {
          var item = sec.entries[j];
          var show = domainMatch && matchesQuery(item, rawQuery, tokens);
          if (show) {
            item.el.removeAttribute("hidden");
            sectionVisible += 1;
            visibleCount += 1;
          } else {
            item.el.setAttribute("hidden", "");
          }
        }

        if (sectionVisible > 0) {
          sec.el.removeAttribute("hidden");
        } else {
          sec.el.setAttribute("hidden", "");
        }
      }

      if (countEl) {
        countEl.textContent = visibleCount + " of " + totalEntries + " exports";
      }
      if (emptyEl) {
        if (visibleCount === 0) {
          emptyEl.removeAttribute("hidden");
        } else {
          emptyEl.setAttribute("hidden", "");
        }
      }
    }

    function resetFilters() {
      activeDomain = "all";
      if (searchInput) {
        searchInput.value = "";
      }
      for (var j = 0; j < filterBtns.length; j += 1) {
        var isAll = (filterBtns[j].getAttribute("data-api-domain") || "") === "all";
        filterBtns[j].classList.toggle("is-active", isAll);
        filterBtns[j].setAttribute("aria-pressed", isAll ? "true" : "false");
      }
      updateFilter();
    }

    function revealHashTarget() {
      var hash = window.location.hash;
      if (!hash || hash.length < 2) {
        return;
      }
      var targetId;
      try {
        targetId = decodeURIComponent(hash.slice(1));
      } catch (_err) {
        targetId = hash.slice(1);
      }
      var targetEl = document.getElementById(targetId);
      if (targetEl && targetEl.hasAttribute("hidden")) {
        resetFilters();
        if (typeof targetEl.scrollIntoView === "function") {
          targetEl.scrollIntoView({ block: "start" });
        }
      }
    }

    if (searchInput) {
      searchInput.addEventListener("input", updateFilter);
      searchInput.addEventListener("search", updateFilter);
      searchInput.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && searchInput.value) {
          searchInput.value = "";
          updateFilter();
        }
      });

      document.addEventListener("keydown", function (event) {
        if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) {
          return;
        }
        var active = document.activeElement;
        var tag = active ? active.tagName : "";
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (active && active.isContentEditable)) {
          return;
        }
        event.preventDefault();
        searchInput.focus();
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener("click", resetFilters);
    }

    for (var b = 0; b < filterBtns.length; b += 1) {
      filterBtns[b].addEventListener("click", function () {
        activeDomain = this.getAttribute("data-api-domain") || "all";
        for (var j = 0; j < filterBtns.length; j += 1) {
          var selected = filterBtns[j] === this;
          filterBtns[j].classList.toggle("is-active", selected);
          filterBtns[j].setAttribute("aria-pressed", selected ? "true" : "false");
        }
        updateFilter();
      });
    }

    window.addEventListener("hashchange", revealHashTarget);
    updateFilter();
    revealHashTarget();
  }

  function initSuiteFilter() {
    var btns = document.querySelectorAll("[data-suite-filter]");
    var rows = document.querySelectorAll("[data-suite-row]");
    var countEl = document.querySelector("[data-suite-count]");
    if (btns.length === 0 || rows.length === 0) {
      return;
    }

    function applyFilter(category) {
      var visible = 0;
      for (var i = 0; i < rows.length; i += 1) {
        var rowCat = rows[i].getAttribute("data-suite-category") || "";
        var show = category === "all" || rowCat === category;
        if (show) {
          rows[i].removeAttribute("hidden");
          visible += 1;
        } else {
          rows[i].setAttribute("hidden", "");
        }
      }
      if (countEl) {
        countEl.textContent = visible + " of " + rows.length + " suites";
      }
    }

    for (var b = 0; b < btns.length; b += 1) {
      btns[b].addEventListener("click", function () {
        var cat = this.getAttribute("data-suite-filter") || "all";
        for (var j = 0; j < btns.length; j += 1) {
          var active = btns[j] === this;
          btns[j].classList.toggle("is-active", active);
          btns[j].setAttribute("aria-pressed", active ? "true" : "false");
        }
        applyFilter(cat);
      });
    }

    applyFilter("all");
  }

  function loadApiIndex() {
    if (!apiIndexPromise) {
      if (typeof window.fetch !== "function") {
        return Promise.reject(new Error("fetch unavailable"));
      }
      var fetchPromise;
      try {
        fetchPromise = window.fetch("./api-index.json");
      } catch (err) {
        return Promise.reject(err);
      }
      apiIndexPromise = Promise.resolve(fetchPromise)
        .then(function (res) {
          if (!res || !res.ok) {
            throw new Error("HTTP " + (res ? res.status : "unknown"));
          }
          return res.json();
        })
        .catch(function (err) {
          apiIndexPromise = null;
          throw err;
        });
    }
    return apiIndexPromise;
  }

  // Progressive read-only WebMCP tool registration (W3C Web Machine Learning CG draft).
  // Feature-detected on document.modelContext / navigator.modelContext; no-op on other browsers.
  function initWebMcp() {
    var modelCtx =
      (typeof document !== "undefined" && document.modelContext) ||
      (typeof navigator !== "undefined" && navigator.modelContext);
    if (!modelCtx || typeof modelCtx.registerTool !== "function") {
      return;
    }

    var register = function (toolDef) {
      try {
        Promise.resolve(modelCtx.registerTool(toolDef)).catch(function () {
          // Ignore registration errors on partial draft implementations.
        });
      } catch (_err) {
        // Ignore synchronous errors on partial draft implementations.
      }
    };

    register({
      name: "search_fijera_api",
      description: "Search Fijera's Python bioimaging API (fijera.api) by keyword and optional domain slug.",
      inputSchema: {
        type: "object",
        properties: {
          query: { type: "string", description: "Keywords to match against function name, signature, or description." },
          domain: { type: "string", description: "Optional domain slug filter (e.g. colocalization, smlm)." },
          limit: { type: "integer", description: "Maximum results to return (default 20, max 50)." },
        },
      },
      execute: function (args) {
        var opts = args || {};
        var normQ = normalizeSearchText(opts.query || "");
        var tokens = normQ ? normQ.split(" ") : [];
        var domainFilter = String(opts.domain || "").trim().toLowerCase();
        var limit = Math.min(Math.max(Number(opts.limit) || 20, 1), 50);

        return loadApiIndex().then(function (idx) {
          var matches = [];
          for (var i = 0; i < idx.domains.length; i += 1) {
            var dom = idx.domains[i];
            if (domainFilter && dom.slug !== domainFilter && normalizeSearchText(dom.title).indexOf(domainFilter) === -1) {
              continue;
            }
            for (var j = 0; j < dom.exports.length; j += 1) {
              var exp = dom.exports[j];
              var hay = normalizeSearchText(exp.name + " " + (exp.sig || "") + " " + exp.desc + " " + dom.title);
              var ok = true;
              for (var t = 0; t < tokens.length; t += 1) {
                if (hay.indexOf(tokens[t]) === -1) {
                  ok = false;
                  break;
                }
              }
              if (ok) {
                matches.push({
                  name: exp.name,
                  domain: dom.title,
                  signature: exp.sig || "",
                  description: exp.desc,
                  url: "./features.html#api-" + exp.name,
                });
                if (matches.length >= limit) {
                  return { version: idx.version, total_api_count: idx.api_count, matches: matches };
                }
              }
            }
          }
          return { version: idx.version, total_api_count: idx.api_count, matches: matches };
        });
      },
    });

    register({
      name: "get_fijera_install_commands",
      description: "Return Fijera pip/bundle installation commands by mode (headless, gui, formats, lif-gpl, codecs, accel, science, all, github, bundle).",
      inputSchema: {
        type: "object",
        properties: {
          mode: { type: "string", description: "Optional install mode ID. Omit to list all modes." },
        },
      },
      execute: function (args) {
        var mode = String((args && args.mode) || "").trim().toLowerCase();
        return loadApiIndex().then(function (idx) {
          var modes = mode
            ? idx.install_modes.filter(function (m) {
                return m.id === mode;
              })
            : idx.install_modes;
          return { version: idx.version, python_requires: idx.python_requires, install_modes: modes };
        });
      },
    });

    register({
      name: "get_fiji_migration_mapping",
      description: "Map Fiji plugins (TrackMate, Coloc 2, DeconvolutionLab, BoneJ, etc.) to Fijera's cleanroom fijera.api equivalents.",
      inputSchema: {
        type: "object",
        properties: {
          plugin: { type: "string", description: "Optional Fiji plugin name substring filter." },
        },
      },
      execute: function (args) {
        var q = normalizeSearchText((args && args.plugin) || "");
        return loadApiIndex().then(function (idx) {
          var mappings = q
            ? idx.fiji_mapping.filter(function (row) {
                return normalizeSearchText(row.fiji + " " + row.fijera.join(" ")).indexOf(q) !== -1;
              })
            : idx.fiji_mapping;
          return { version: idx.version, mappings: mappings };
        });
      },
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    initMobileNav();
    initTabGroups();
    initCopyButtons();
    initMarkdownCopy();
    initApiCopy();
    initApiExplorer();
    initSuiteFilter();
    initWebMcp();
  });
})();
