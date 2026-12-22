/**
 * Table Row Density Manager (#2446)
 * =================================
 * Toggles tracker, history, and question bank tables between 'comfortable'
 * (default) and 'compact' row spacing, persists per student in localStorage
 * and SQLite via /api/preferences/table-density.
 */
(function (root, factory) {
  if (typeof module !== "undefined" && module.exports) {
    module.exports = factory();
  } else {
    var api = factory();
    root.TableDensityManager = api;
    api.applyInitialDensity();
    if (typeof document !== "undefined") {
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", api.initControls);
      } else {
        api.initControls();
      }
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var STORAGE_KEY_PREFIX = "placement_table_density_v1";
  var VALID_DENSITIES = ["comfortable", "compact"];
  var DEFAULT_DENSITY = "comfortable";

  function getLocalStorage() {
    try {
      return typeof localStorage !== "undefined" ? localStorage : null;
    } catch (_err) {
      return null;
    }
  }

  function normalizeDensity(value) {
    if (typeof value !== "string") return DEFAULT_DENSITY;
    var cleaned = value.trim().toLowerCase();
    return cleaned === "compact" ? "compact" : DEFAULT_DENSITY;
  }

  function isValidDensity(value) {
    if (typeof value !== "string") return false;
    var cleaned = value.trim().toLowerCase();
    return cleaned === "comfortable" || cleaned === "compact";
  }

  function getStudentKey(rootDoc) {
    var doc = rootDoc || (typeof document !== "undefined" ? document : null);
    if (!doc || !doc.documentElement) return "guest";
    var attr = doc.documentElement.getAttribute("data-density-student");
    var cleaned = typeof attr === "string" ? attr.trim() : "";
    return cleaned || "guest";
  }

  function buildStorageKey(studentKey) {
    var key = typeof studentKey === "string" && studentKey.trim() ? studentKey.trim() : "guest";
    return STORAGE_KEY_PREFIX + ":" + key;
  }

  function loadStoredDensity(studentKey, storage) {
    var store = storage || getLocalStorage();
    if (!store) return null;
    try {
      var raw = store.getItem(buildStorageKey(studentKey));
      return isValidDensity(raw) ? normalizeDensity(raw) : null;
    } catch (_err) {
      return null;
    }
  }

  function saveStoredDensity(density, studentKey, storage) {
    var store = storage || getLocalStorage();
    var normalized = normalizeDensity(density);
    if (!store) return normalized;
    try {
      store.setItem(buildStorageKey(studentKey), normalized);
    } catch (_err) {}
    return normalized;
  }

  function resolveInitialDensity(serverAttr, storedValue, studentKey) {
    var cleanKey = typeof studentKey === "string" ? studentKey.trim() : "";
    if (cleanKey && cleanKey !== "guest" && isValidDensity(serverAttr)) {
      return normalizeDensity(serverAttr);
    }
    if (isValidDensity(storedValue)) {
      return normalizeDensity(storedValue);
    }
    if (isValidDensity(serverAttr)) {
      return normalizeDensity(serverAttr);
    }
    return DEFAULT_DENSITY;
  }

  function syncControlElements(density, rootDoc) {
    var doc = rootDoc || (typeof document !== "undefined" ? document : null);
    if (!doc) return;

    var selects = doc.querySelectorAll(".table-density-select");
    for (var i = 0; i < selects.length; i++) {
      selects[i].value = density;
    }

    var switches = doc.querySelectorAll("#tableDensitySwitch, .table-density-switch");
    for (var j = 0; j < switches.length; j++) {
      switches[j].checked = density === "compact";
      switches[j].setAttribute("aria-checked", density === "compact" ? "true" : "false");
    }

    var buttons = doc.querySelectorAll(".table-density-toggle-btn");
    for (var k = 0; k < buttons.length; k++) {
      var btn = buttons[k];
      var isCompact = density === "compact";
      btn.setAttribute("aria-pressed", isCompact ? "true" : "false");
      btn.setAttribute("data-density-value", density);
      if (btn.classList) {
        btn.classList.toggle("active", isCompact);
      }
      var labelEl = btn.querySelector(".table-density-label");
      if (labelEl) {
        labelEl.textContent = isCompact ? "Compact" : "Comfortable";
      }
    }

    var choiceBtns = doc.querySelectorAll("[data-density-choice]");
    for (var m = 0; m < choiceBtns.length; m++) {
      var choice = normalizeDensity(choiceBtns[m].getAttribute("data-density-choice"));
      var selected = choice === density;
      choiceBtns[m].setAttribute("aria-pressed", selected ? "true" : "false");
      if (choiceBtns[m].classList) {
        choiceBtns[m].classList.toggle("active", selected);
        choiceBtns[m].classList.toggle("btn-primary", selected);
        choiceBtns[m].classList.toggle("btn-outline-secondary", !selected);
      }
    }
  }

  function applyDensity(density, rootDoc) {
    var normalized = normalizeDensity(density);
    var doc = rootDoc || (typeof document !== "undefined" ? document : null);
    if (!doc || !doc.documentElement) return normalized;

    doc.documentElement.setAttribute("data-table-density", normalized);
    if (doc.documentElement.classList) {
      doc.documentElement.classList.toggle("table-density-compact", normalized === "compact");
    }
    syncControlElements(normalized, doc);

    if (typeof CustomEvent !== "undefined" && typeof doc.dispatchEvent === "function") {
      try {
        doc.dispatchEvent(
          new CustomEvent("table-density-changed", {
            detail: { density: normalized },
          })
        );
      } catch (_err) {}
    }
    return normalized;
  }

  function applyInitialDensity(rootDoc, storage) {
    var doc = rootDoc || (typeof document !== "undefined" ? document : null);
    var studentKey = getStudentKey(doc);
    var serverAttr =
      doc && doc.documentElement ? doc.documentElement.getAttribute("data-table-density") : null;
    var stored = loadStoredDensity(studentKey, storage);
    var resolved = resolveInitialDensity(serverAttr, stored, studentKey);
    saveStoredDensity(resolved, studentKey, storage);
    return applyDensity(resolved, doc);
  }

  function syncWithServer(density, rootDoc) {
    if (typeof fetch !== "function") return Promise.resolve(null);
    var doc = rootDoc || (typeof document !== "undefined" ? document : null);
    var csrfMeta = doc ? doc.querySelector('meta[name="csrf-token"]') : null;
    var csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";
    var headers = { "Content-Type": "application/json" };
    if (csrfToken) {
      headers["X-CSRFToken"] = csrfToken;
    }
    return fetch("/api/preferences/table-density", {
      method: "POST",
      headers: headers,
      credentials: "same-origin",
      body: JSON.stringify({ table_density: density }),
    })
      .then(function (res) {
        return res.ok ? res.json() : null;
      })
      .catch(function () {
        return null;
      });
  }

  function setDensity(density, options) {
    var opts = options || {};
    var normalized = normalizeDensity(density);
    var doc = opts.document || (typeof document !== "undefined" ? document : null);
    var studentKey = getStudentKey(doc);
    saveStoredDensity(normalized, studentKey, opts.storage);
    applyDensity(normalized, doc);
    if (!opts.skipSync) {
      syncWithServer(normalized, doc);
    }
    return normalized;
  }

  function toggleDensity(options) {
    var doc = (options && options.document) || (typeof document !== "undefined" ? document : null);
    var current =
      doc && doc.documentElement
        ? normalizeDensity(doc.documentElement.getAttribute("data-table-density"))
        : DEFAULT_DENSITY;
    var next = current === "compact" ? "comfortable" : "compact";
    return setDensity(next, options);
  }

  function initControls() {
    if (typeof document === "undefined") return;
    var current =
      document.documentElement
        ? normalizeDensity(document.documentElement.getAttribute("data-table-density"))
        : DEFAULT_DENSITY;
    syncControlElements(current, document);

    var selects = document.querySelectorAll(".table-density-select");
    for (var i = 0; i < selects.length; i++) {
      if (selects[i].dataset.densityBound === "true") continue;
      selects[i].dataset.densityBound = "true";
      selects[i].addEventListener("change", function (event) {
        setDensity(event.target.value);
      });
    }

    var switches = document.querySelectorAll("#tableDensitySwitch, .table-density-switch");
    for (var j = 0; j < switches.length; j++) {
      if (switches[j].dataset.densityBound === "true") continue;
      switches[j].dataset.densityBound = "true";
      switches[j].addEventListener("change", function (event) {
        setDensity(event.target.checked ? "compact" : "comfortable");
      });
    }

    var toggleBtns = document.querySelectorAll(".table-density-toggle-btn");
    for (var k = 0; k < toggleBtns.length; k++) {
      if (toggleBtns[k].dataset.densityBound === "true") continue;
      toggleBtns[k].dataset.densityBound = "true";
      toggleBtns[k].addEventListener("click", function () {
        toggleDensity();
      });
    }

    var choiceBtns = document.querySelectorAll("[data-density-choice]");
    for (var m = 0; m < choiceBtns.length; m++) {
      if (choiceBtns[m].dataset.densityBound === "true") continue;
      choiceBtns[m].dataset.densityBound = "true";
      choiceBtns[m].addEventListener("click", function (event) {
        var target = event.currentTarget;
        setDensity(target.getAttribute("data-density-choice"));
      });
    }
  }

  return {
    STORAGE_KEY_PREFIX: STORAGE_KEY_PREFIX,
    VALID_DENSITIES: VALID_DENSITIES,
    DEFAULT_DENSITY: DEFAULT_DENSITY,
    normalizeDensity: normalizeDensity,
    isValidDensity: isValidDensity,
    getStudentKey: getStudentKey,
    buildStorageKey: buildStorageKey,
    resolveInitialDensity: resolveInitialDensity,
    applyDensity: applyDensity,
    applyInitialDensity: applyInitialDensity,
    setDensity: setDensity,
    toggleDensity: toggleDensity,
    initControls: initControls,
  };
});
