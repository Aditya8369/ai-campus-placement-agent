/**
 * Persistent Lite Mode & Slow-Connection Assistant (#1943)
 * =======================================================
 * - Disables heavy blur effects, decorative animations, and optional scripts.
 * - Persists choice in localStorage (with sessionStorage fallback).
 * - Suggests Lite mode non-blockingly when Network Information API indicates
 *   a slow connection (saveData, slow-2g, 2g, 3g, or low downlink).
 */
(function (root, factory) {
  if (typeof module !== "undefined" && module.exports) {
    module.exports = factory();
  } else {
    var api = factory();
    root.LiteMode = api;
    api.applyInitialLiteMode();
    if (typeof document !== "undefined") {
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", api.initLiteModeUI);
      } else {
        api.initLiteModeUI();
      }
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var STORAGE_KEY = "placement_lite_mode_v1";
  var DISMISSED_KEY = "placement_lite_suggestion_dismissed_v1";
  var SLOW_EFFECTIVE_TYPES = { "slow-2g": true, "2g": true, "3g": true };

  function readStorage(key) {
    try {
      if (typeof localStorage !== "undefined" && localStorage) {
        var val = localStorage.getItem(key);
        if (val !== null) return val;
      }
    } catch (e) {}
    try {
      if (typeof sessionStorage !== "undefined" && sessionStorage) {
        return sessionStorage.getItem(key);
      }
    } catch (e) {}
    return null;
  }

  function writeStorage(key, value) {
    try {
      if (typeof localStorage !== "undefined" && localStorage) {
        localStorage.setItem(key, String(value));
      }
    } catch (e) {}
    try {
      if (typeof sessionStorage !== "undefined" && sessionStorage) {
        sessionStorage.setItem(key, String(value));
      }
    } catch (e) {}
  }

  function isSlowConnection(connection) {
    if (!connection || typeof connection !== "object") {
      return false;
    }
    if (connection.saveData === true) {
      return true;
    }
    var eff = typeof connection.effectiveType === "string"
      ? connection.effectiveType.trim().toLowerCase()
      : "";
    if (eff && SLOW_EFFECTIVE_TYPES[eff]) {
      return true;
    }
    if (typeof connection.downlink === "number" && connection.downlink > 0 && connection.downlink < 1.5) {
      return true;
    }
    return false;
  }

  function getLiteModePreference() {
    return readStorage(STORAGE_KEY) === "true";
  }

  function applyLiteMode(enabled) {
    var isLite = Boolean(enabled);
    if (typeof window !== "undefined") {
      window.__LITE_MODE__ = isLite;
      if (isLite && window.Chart && window.Chart.defaults) {
        window.Chart.defaults.animation = false;
      }
    }
    if (typeof document !== "undefined" && document.documentElement) {
      var docEl = document.documentElement;
      if (isLite) {
        docEl.setAttribute("data-lite-mode", "true");
        docEl.classList.add("lite-mode");
      } else {
        docEl.removeAttribute("data-lite-mode");
        docEl.classList.remove("lite-mode");
      }
    }
    return isLite;
  }

  function updateLiteControls(isLite) {
    if (typeof document === "undefined") return;

    document.querySelectorAll(".lite-mode-toggle-btn").forEach(function (btn) {
      btn.setAttribute("aria-pressed", isLite ? "true" : "false");
      btn.classList.toggle("btn-primary", isLite);
      btn.classList.toggle("btn-outline-secondary", !isLite);
      var labelSpan = btn.querySelector(".lite-mode-btn-label");
      if (labelSpan) {
        labelSpan.textContent = isLite ? "Lite: On" : "Lite";
      }
      btn.title = isLite
        ? "Lite mode is On (blur, animations & optional scripts disabled)"
        : "Enable Lite mode for faster loading on slow networks";
    });

    document.querySelectorAll(".lite-mode-switch").forEach(function (sw) {
      sw.checked = Boolean(isLite);
    });

    if (isLite) {
      var banner = document.getElementById("liteModeSuggestionBanner");
      if (banner) {
        banner.classList.add("d-none");
      }
    }
  }

  function setLiteModePreference(enabled) {
    var isLite = applyLiteMode(enabled);
    writeStorage(STORAGE_KEY, isLite ? "true" : "false");
    updateLiteControls(isLite);

    if (typeof window !== "undefined" && typeof CustomEvent === "function") {
      try {
        window.dispatchEvent(new CustomEvent("litemodechange", { detail: { enabled: isLite } }));
      } catch (e) {}
    }
    return isLite;
  }

  function toggleLiteMode() {
    return setLiteModePreference(!getLiteModePreference());
  }

  function getBrowserConnection() {
    if (typeof navigator === "undefined" || !navigator) return null;
    return navigator.connection || navigator.mozConnection || navigator.webkitConnection || null;
  }

  function shouldSuggestLiteMode(connection) {
    if (getLiteModePreference()) return false;
    if (readStorage(DISMISSED_KEY) === "true") return false;
    return isSlowConnection(connection);
  }

  function injectSlowConnectionBanner() {
    if (typeof document === "undefined") return null;
    if (!shouldSuggestLiteMode(getBrowserConnection())) return null;
    if (document.getElementById("liteModeSuggestionBanner")) return null;

    var banner = document.createElement("div");
    banner.id = "liteModeSuggestionBanner";
    banner.className = "alert alert-info border small d-flex flex-wrap justify-content-between align-items-center gap-2 container my-2 py-2";
    banner.setAttribute("role", "status");
    banner.setAttribute("aria-live", "polite");

    var textSpan = document.createElement("span");
    textSpan.textContent = "Slow connection detected. Switch to Lite mode to skip blur effects, animations, and optional scripts.";

    var actions = document.createElement("div");
    actions.className = "d-flex gap-2";

    var enableBtn = document.createElement("button");
    enableBtn.type = "button";
    enableBtn.id = "btnEnableLiteFromBanner";
    enableBtn.className = "btn btn-sm btn-primary";
    enableBtn.textContent = "Enable Lite mode";
    enableBtn.addEventListener("click", function () {
      setLiteModePreference(true);
      banner.remove();
    });

    var dismissBtn = document.createElement("button");
    dismissBtn.type = "button";
    dismissBtn.id = "btnDismissLiteBanner";
    dismissBtn.className = "btn btn-sm btn-outline-secondary";
    dismissBtn.textContent = "Dismiss";
    dismissBtn.addEventListener("click", function () {
      writeStorage(DISMISSED_KEY, "true");
      banner.remove();
    });

    actions.appendChild(enableBtn);
    actions.appendChild(dismissBtn);
    banner.appendChild(textSpan);
    banner.appendChild(actions);

    var mainEl = document.querySelector("main") || document.body;
    if (mainEl && mainEl.parentNode && mainEl.tagName === "MAIN") {
      mainEl.parentNode.insertBefore(banner, mainEl);
    } else if (document.body) {
      document.body.insertBefore(banner, document.body.firstChild);
    }
    return banner;
  }

  function applyInitialLiteMode() {
    return applyLiteMode(getLiteModePreference());
  }

  function initLiteModeUI() {
    var current = getLiteModePreference();
    applyLiteMode(current);
    updateLiteControls(current);

    if (typeof document === "undefined") return;

    document.querySelectorAll(".lite-mode-toggle-btn").forEach(function (btn) {
      if (btn.dataset.liteBound === "1") return;
      btn.dataset.liteBound = "1";
      btn.addEventListener("click", function () {
        toggleLiteMode();
      });
    });

    document.querySelectorAll(".lite-mode-switch").forEach(function (sw) {
      if (sw.dataset.liteBound === "1") return;
      sw.dataset.liteBound = "1";
      sw.addEventListener("change", function () {
        setLiteModePreference(sw.checked);
      });
    });

    injectSlowConnectionBanner();
  }

  return {
    STORAGE_KEY: STORAGE_KEY,
    DISMISSED_KEY: DISMISSED_KEY,
    isSlowConnection: isSlowConnection,
    shouldSuggestLiteMode: shouldSuggestLiteMode,
    getLiteModePreference: getLiteModePreference,
    setLiteModePreference: setLiteModePreference,
    toggleLiteMode: toggleLiteMode,
    applyInitialLiteMode: applyInitialLiteMode,
    initLiteModeUI: initLiteModeUI,
  };
});
