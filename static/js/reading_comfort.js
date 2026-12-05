/**
 * Reading Comfort & Accessibility Typography Manager (#1223)
 * ==========================================================
 * - Adjusts font size (4 steps: 14px, 16px, 18px, 20px), line spacing,
 *   letter spacing, and optional self-hosted OpenDyslexic typeface via CSS variables.
 * - Persists in browser localStorage for logged-out pages and syncs with
 *   /api/preferences/reading-comfort per user when authenticated.
 */
(function (root, factory) {
  if (typeof module !== "undefined" && module.exports) {
    module.exports = factory();
  } else {
    var api = factory();
    root.ReadingComfort = api;
    api.applyInitialPreferences();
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

  var STORAGE_KEY = "readingComfortPreferences";
  var DEFAULT_FONT_FAMILY = "'Outfit', 'Inter', -apple-system, sans-serif";
  var DYSLEXIC_FONT_FAMILY = "'OpenDyslexic', 'Outfit', 'Inter', -apple-system, sans-serif";
  var FONT_SIZE_PX = { 1: 14, 2: 16, 3: 18, 4: 20 };
  var LINE_CHOICES = [1.4, 1.6, 1.8, 2.0];
  var LETTER_CHOICES = [0.0, 0.02, 0.05, 0.08];

  var DEFAULTS = {
    font_size_step: 2,
    line_spacing: 1.6,
    letter_spacing: 0.0,
    dyslexic_font: false,
  };

  function getLocalStorage() {
    try {
      return typeof localStorage !== "undefined" ? localStorage : null;
    } catch (e) {
      return null;
    }
  }

  function nearest(val, allowed, fallback) {
    var num = parseFloat(val);
    if (isNaN(num)) return fallback;
    var best = allowed[0];
    var bestDiff = Math.abs(best - num);
    for (var i = 1; i < allowed.length; i++) {
      var diff = Math.abs(allowed[i] - num);
      if (diff < bestDiff) {
        best = allowed[i];
        bestDiff = diff;
      }
    }
    return best;
  }

  function normalizePreferences(raw) {
    var src = raw && typeof raw === "object" ? raw : {};
    var step = parseInt(src.font_size_step, 10);
    if (isNaN(step) || step < 1 || step > 4) step = DEFAULTS.font_size_step;

    var lineSpacing = nearest(src.line_spacing, LINE_CHOICES, DEFAULTS.line_spacing);
    var letterSpacing = nearest(src.letter_spacing, LETTER_CHOICES, DEFAULTS.letter_spacing);
    var dyslexic = !!src.dyslexic_font;

    return {
      font_size_step: step,
      font_size_px: FONT_SIZE_PX[step],
      line_spacing: lineSpacing,
      letter_spacing: letterSpacing,
      dyslexic_font: dyslexic,
    };
  }

  function loadStoredPreferences() {
    var store = getLocalStorage();
    if (!store) return normalizePreferences(DEFAULTS);
    try {
      var raw = store.getItem(STORAGE_KEY);
      if (!raw) return normalizePreferences(DEFAULTS);
      return normalizePreferences(JSON.parse(raw));
    } catch (e) {
      return normalizePreferences(DEFAULTS);
    }
  }

  function saveStoredPreferences(prefs) {
    var norm = normalizePreferences(prefs);
    var store = getLocalStorage();
    if (store) {
      try {
        store.setItem(STORAGE_KEY, JSON.stringify({
          font_size_step: norm.font_size_step,
          line_spacing: norm.line_spacing,
          letter_spacing: norm.letter_spacing,
          dyslexic_font: norm.dyslexic_font,
        }));
      } catch (e) {
        // Ignore storage quota errors cleanly
      }
    }
    return norm;
  }

  function applyPreferences(prefs) {
    var norm = normalizePreferences(prefs);
    if (typeof document !== "undefined" && document.documentElement) {
      var rootEl = document.documentElement;
      rootEl.style.setProperty("--reading-root-font-size", norm.font_size_px + "px");
      rootEl.style.setProperty("--reading-line-height", String(norm.line_spacing));
      rootEl.style.setProperty("--reading-letter-spacing", norm.letter_spacing + "em");
      rootEl.style.setProperty(
        "--reading-font-family",
        norm.dyslexic_font ? DYSLEXIC_FONT_FAMILY : DEFAULT_FONT_FAMILY
      );
      rootEl.setAttribute("data-reading-font-step", String(norm.font_size_step));
      rootEl.setAttribute("data-reading-dyslexic", norm.dyslexic_font ? "true" : "false");
    }
    syncControlUI(norm);
    return norm;
  }

  function syncControlUI(prefs) {
    if (typeof document === "undefined") return;
    var norm = normalizePreferences(prefs);

    document.querySelectorAll(".rc-font-step-btn").forEach(function (btn) {
      var step = parseInt(btn.getAttribute("data-font-step"), 10);
      var active = step === norm.font_size_step;
      btn.classList.toggle("btn-primary", active);
      btn.classList.toggle("active", active);
      btn.classList.toggle("btn-outline-secondary", !active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });

    document.querySelectorAll(".rc-line-spacing-select").forEach(function (sel) {
      sel.value = String(norm.line_spacing);
    });

    document.querySelectorAll(".rc-letter-spacing-select").forEach(function (sel) {
      sel.value = String(norm.letter_spacing);
    });

    document.querySelectorAll(".rc-dyslexic-toggle").forEach(function (chk) {
      chk.checked = norm.dyslexic_font;
    });

    document.querySelectorAll(".rc-status-label").forEach(function (lbl) {
      lbl.textContent =
        norm.font_size_px +
        "px · Line " +
        norm.line_spacing +
        " · Letter +" +
        norm.letter_spacing +
        "em" +
        (norm.dyslexic_font ? " · OpenDyslexic" : "");
    });
  }

  function persistToServer(norm) {
    if (typeof fetch !== "function") return;
    var meta = typeof document !== "undefined" ? document.querySelector('meta[name="csrf-token"]') : null;
    var headers = { "Content-Type": "application/json" };
    if (meta && meta.getAttribute("content")) {
      headers["X-CSRFToken"] = meta.getAttribute("content");
    }
    try {
      fetch("/api/preferences/reading-comfort", {
        method: "POST",
        headers: headers,
        body: JSON.stringify({
          font_size_step: norm.font_size_step,
          line_spacing: norm.line_spacing,
          letter_spacing: norm.letter_spacing,
          dyslexic_font: norm.dyslexic_font,
        }),
      }).catch(function () {});
    } catch (e) {
      // Non-fatal in offline/static previews
    }
  }

  function updatePreferences(patch, skipServerSync) {
    var current = loadStoredPreferences();
    var merged = Object.assign({}, current, patch || {});
    var saved = saveStoredPreferences(merged);
    applyPreferences(saved);
    if (!skipServerSync) {
      persistToServer(saved);
    }
    return saved;
  }

  function resetPreferences() {
    return updatePreferences(DEFAULTS, false);
  }

  function applyInitialPreferences() {
    return applyPreferences(loadStoredPreferences());
  }

  function initControls() {
    if (typeof document === "undefined") return;
    var current = applyInitialPreferences();

    document.querySelectorAll(".rc-font-step-btn").forEach(function (btn) {
      if (btn.dataset.rcBound === "1") return;
      btn.dataset.rcBound = "1";
      btn.addEventListener("click", function () {
        var step = parseInt(this.getAttribute("data-font-step"), 10);
        updatePreferences({ font_size_step: step }, false);
      });
    });

    document.querySelectorAll(".rc-line-spacing-select").forEach(function (sel) {
      if (sel.dataset.rcBound === "1") return;
      sel.dataset.rcBound = "1";
      sel.addEventListener("change", function () {
        updatePreferences({ line_spacing: parseFloat(this.value) }, false);
      });
    });

    document.querySelectorAll(".rc-letter-spacing-select").forEach(function (sel) {
      if (sel.dataset.rcBound === "1") return;
      sel.dataset.rcBound = "1";
      sel.addEventListener("change", function () {
        updatePreferences({ letter_spacing: parseFloat(this.value) }, false);
      });
    });

    document.querySelectorAll(".rc-dyslexic-toggle").forEach(function (chk) {
      if (chk.dataset.rcBound === "1") return;
      chk.dataset.rcBound = "1";
      chk.addEventListener("change", function () {
        updatePreferences({ dyslexic_font: !!this.checked }, false);
      });
    });

    document.querySelectorAll(".rc-reset-btn").forEach(function (btn) {
      if (btn.dataset.rcBound === "1") return;
      btn.dataset.rcBound = "1";
      btn.addEventListener("click", function () {
        resetPreferences();
      });
    });

    // Hydrate from server when signed in so preferences roam across devices per user
    if (typeof fetch === "function") {
      try {
        fetch("/api/preferences/reading-comfort")
          .then(function (r) { return r.ok ? r.json() : null; })
          .then(function (data) {
            if (data && data.success && data.authenticated && data.preferences) {
              var saved = saveStoredPreferences(data.preferences);
              applyPreferences(saved);
            } else {
              syncControlUI(current);
            }
          })
          .catch(function () {});
      } catch (e) {
        // Ignore network errors
      }
    }
  }

  return {
    DEFAULTS: DEFAULTS,
    FONT_SIZE_PX: FONT_SIZE_PX,
    normalizePreferences: normalizePreferences,
    loadStoredPreferences: loadStoredPreferences,
    saveStoredPreferences: saveStoredPreferences,
    applyPreferences: applyPreferences,
    updatePreferences: updatePreferences,
    resetPreferences: resetPreferences,
    applyInitialPreferences: applyInitialPreferences,
    initControls: initControls,
  };
});
