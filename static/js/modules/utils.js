/**
 * Shared Utilities Module (static/js/modules/utils.js)
 * ====================================================
 * Common frontend helper functions:
 * - CSRF token retrieval & fetch request interceptor (#300)
 * - Safe HTML entity escaping
 * - Floating toast notifications (accessible aria-live region)
 * - Clipboard copy helper with fallback for non-secure contexts
 * - String and text counting helpers
 */

/**
 * Retrieves CSRF token from page meta tag or hidden input field.
 * @returns {string}
 */
export function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  if (meta && meta.getAttribute("content")) {
    return meta.getAttribute("content");
  }
  const input = document.querySelector('input[name="csrf_token"]');
  if (input && input.value) {
    return input.value;
  }
  return "";
}

/**
 * Escapes unsafe HTML characters to prevent XSS.
 * @param {string|any} str
 * @returns {string}
 */
export function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  if (typeof str !== "string") str = String(str);
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

/**
 * Initializes automatic CSRF header injection for window.fetch.
 */
export function initCsrfFetch() {
  if (typeof window === "undefined" || typeof window.fetch !== "function") return;
  if (window.__csrfFetchInitialized) return;
  window.__csrfFetchInitialized = true;

  const originalFetch = window.fetch;
  window.fetch = function (resource, init) {
    init = init || {};
    const method = (init.method || "GET").toUpperCase();
    if (["POST", "PUT", "DELETE", "PATCH"].includes(method)) {
      const token = getCsrfToken();
      if (token) {
        if (!init.headers) {
          init.headers = {};
        }
        if (init.headers instanceof Headers) {
          if (!init.headers.has("X-CSRFToken")) {
            init.headers.append("X-CSRFToken", token);
          }
          if (!init.headers.has("X-CSRF-Token")) {
            init.headers.append("X-CSRF-Token", token);
          }
        } else if (Array.isArray(init.headers)) {
          const hasCsrf = init.headers.some(
            ([k]) => k.toLowerCase() === "x-csrftoken" || k.toLowerCase() === "x-csrf-token"
          );
          if (!hasCsrf) {
            init.headers.push(["X-CSRFToken", token]);
            init.headers.push(["X-CSRF-Token", token]);
          }
        } else {
          if (!init.headers["X-CSRFToken"] && !init.headers["x-csrftoken"]) {
            init.headers["X-CSRFToken"] = token;
          }
          if (!init.headers["X-CSRF-Token"] && !init.headers["x-csrf-token"]) {
            init.headers["X-CSRF-Token"] = token;
          }
        }
      }
    }
    return originalFetch.call(this, resource, init);
  };
}

// Auto-initialize CSRF interceptor on module load
initCsrfFetch();

/**
 * Custom fetch wrapper that ensures CSRF headers and JSON defaults.
 * @param {string} url
 * @param {RequestInit} options
 * @returns {Promise<Response>}
 */
export async function apiFetch(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});

  if (["POST", "PUT", "DELETE", "PATCH"].includes(method)) {
    const token = getCsrfToken();
    if (token) {
      if (!headers.has("X-CSRFToken")) headers.set("X-CSRFToken", token);
      if (!headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", token);
    }
    if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
  }

  return fetch(url, { ...options, headers });
}

/**
 * Gets or creates the global toast container.
 * @returns {HTMLElement}
 */
export function getOrCreateToastContainer() {
  let container = document.getElementById("globalToastContainer");
  if (!container) {
    container = document.getElementById("copyToastContainer");
  }
  if (!container) {
    container = document.createElement("div");
    container.id = "globalToastContainer";
    container.className = "copy-toast-container";
    container.setAttribute("aria-live", "polite");
    container.setAttribute("aria-atomic", "true");
    document.body.appendChild(container);
  }
  return container;
}

/**
 * Displays a non-intrusive floating toast notification.
 * @param {string} message
 * @param {boolean|string} typeOrIsSuccess
 */
export function showToast(message, typeOrIsSuccess = "info") {
  const container = getOrCreateToastContainer();
  const toast = document.createElement("div");
  toast.className = "copy-toast";
  toast.setAttribute("role", "status");

  let iconClass = "fa-solid fa-circle-info text-primary";
  if (typeOrIsSuccess === true || typeOrIsSuccess === "success") {
    iconClass = "fa-solid fa-circle-check text-success";
  } else if (typeOrIsSuccess === false || typeOrIsSuccess === "error" || typeOrIsSuccess === "danger") {
    iconClass = "fa-solid fa-circle-exclamation text-danger";
  } else if (typeOrIsSuccess === "warning") {
    iconClass = "fa-solid fa-triangle-exclamation text-warning";
  }

  toast.innerHTML = `
    <i class="${iconClass} flex-shrink-0"></i>
    <span class="flex-grow-1">${escapeHtml(message)}</span>
  `;

  container.appendChild(toast);

  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      toast.classList.add("show");
    });
  });

  setTimeout(() => {
    toast.classList.remove("show");
    toast.classList.add("fade-out");
    setTimeout(() => {
      if (toast.parentNode) toast.parentNode.removeChild(toast);
    }, 300);
  }, 2600);
}

// Make showToast accessible globally for inline script hooks
if (typeof window !== "undefined") {
  window.showToast = showToast;
  window.escapeHtml = escapeHtml;
  window.getCsrfToken = getCsrfToken;
}

/**
 * Modern clipboard helper with fallback for insecure or older contexts.
 * @param {string} text
 * @returns {Promise<boolean>}
 */
/**
 * Extracts clean plain text from a DOM element or string, stripping HTML tags,
 * badge labels (`.badge`), and embedded action buttons (#1245).
 * @param {string|HTMLElement|null} source
 * @returns {string}
 */
export function extractPlainText(source) {
  if (source === null || source === undefined) return "";
  if (typeof source === "string") {
    return source.replace(/\r\n?/g, "\n").trim();
  }
  if (typeof source.value === "string" && (source.tagName === "TEXTAREA" || source.tagName === "INPUT")) {
    return source.value.replace(/\r\n?/g, "\n").trim();
  }
  if (typeof source.cloneNode === "function") {
    const clone = source.cloneNode(true);
    if (typeof clone.querySelectorAll === "function") {
      clone
        .querySelectorAll(".badge, button, [data-copy-ignore], .copy-toast-container, svg, i[aria-hidden='true']")
        .forEach((el) => {
          if (typeof el.remove === "function") {
            el.remove();
          } else if (el.parentNode) {
            el.parentNode.removeChild(el);
          }
        });
    }
    const raw = clone.innerText !== undefined ? clone.innerText : clone.textContent || "";
    return String(raw)
      .replace(/\r\n?/g, "\n")
      .replace(/[ \t]+/g, " ")
      .replace(/ *\n */g, "\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }
  const fallback = source.innerText !== undefined ? source.innerText : source.textContent || "";
  return String(fallback).replace(/\r\n?/g, "\n").trim();
}

/**
 * Updates a dedicated polite ARIA live region for screen-reader copy confirmation (#1245).
 * @param {string} message
 * @param {Document} [doc]
 */
export function announceCopyStatus(message, doc = typeof document !== "undefined" ? document : null) {
  if (!doc || typeof doc.getElementById !== "function" || !doc.body) return;
  let region = doc.getElementById("copySrLiveRegion");
  if (!region && typeof doc.createElement === "function") {
    region = doc.createElement("div");
    region.id = "copySrLiveRegion";
    region.className = "visually-hidden";
    region.setAttribute("role", "status");
    region.setAttribute("aria-live", "polite");
    region.setAttribute("aria-atomic", "true");
    doc.body.appendChild(region);
  }
  if (region) {
    region.textContent = "";
    region.textContent = String(message || "");
  }
}

function isClipboardPermissionError(err) {
  if (!err) return false;
  const name = String(err.name || "");
  const msg = String(err.message || "");
  return name === "NotAllowedError" || name === "SecurityError" || /permission|denied|notallowed/i.test(msg);
}

/**
 * Writes plain text using the modern Clipboard API with an accessible execCommand fallback (#1245).
 * Returns structured status so callers can surface specific permission-denied messages.
 * @param {string} text
 * @param {object} [deps]
 * @returns {Promise<{ok: boolean, method: string, permissionDenied: boolean, error: any}>}
 */
export async function writeToClipboard(text, deps = {}) {
  const clean = extractPlainText(text);
  if (!clean) {
    return { ok: false, method: "none", permissionDenied: false, error: new Error("Nothing to copy") };
  }

  const nav = deps.navigator !== undefined ? deps.navigator : (typeof navigator !== "undefined" ? navigator : null);
  const win = deps.window !== undefined ? deps.window : (typeof window !== "undefined" ? window : null);
  const doc = deps.document !== undefined ? deps.document : (typeof document !== "undefined" ? document : null);

  let permissionDenied = false;
  let lastError = null;

  if (
    nav &&
    nav.clipboard &&
    typeof nav.clipboard.writeText === "function" &&
    (!win || win.isSecureContext !== false)
  ) {
    try {
      await nav.clipboard.writeText(clean);
      return { ok: true, method: "clipboard", permissionDenied: false, error: null };
    } catch (err) {
      lastError = err;
      permissionDenied = isClipboardPermissionError(err);
      console.warn("navigator.clipboard.writeText failed, falling back:", err);
    }
  }

  if (doc && typeof doc.createElement === "function" && typeof doc.execCommand === "function" && doc.body) {
    let textarea = null;
    try {
      textarea = doc.createElement("textarea");
      textarea.value = clean;
      textarea.setAttribute("readonly", "");
      textarea.setAttribute("aria-hidden", "true");
      if (textarea.style) {
        textarea.style.position = "fixed";
        textarea.style.top = "-9999px";
        textarea.style.left = "-9999px";
      }
      doc.body.appendChild(textarea);
      if (typeof textarea.focus === "function") textarea.focus();
      if (typeof textarea.select === "function") textarea.select();
      if (typeof textarea.setSelectionRange === "function") textarea.setSelectionRange(0, clean.length);
      const successful = Boolean(doc.execCommand("copy"));
      if (successful) {
        return { ok: true, method: "execCommand", permissionDenied: false, error: null };
      }
      lastError = new Error("execCommand('copy') returned false");
    } catch (err) {
      lastError = err;
      if (!permissionDenied) permissionDenied = isClipboardPermissionError(err);
      console.error("document.execCommand fallback copy failed:", err);
    } finally {
      if (textarea && textarea.parentNode && typeof textarea.parentNode.removeChild === "function") {
        textarea.parentNode.removeChild(textarea);
      } else if (textarea && doc.body && typeof doc.body.removeChild === "function") {
        try {
          doc.body.removeChild(textarea);
        } catch (_e) {}
      }
    }
  }

  return { ok: false, method: "none", permissionDenied, error: lastError };
}

/**
 * Copies plain text from an element or string, updating button confirmation for 2 seconds,
 * announcing to screen readers, and returning a helpful permission-denied error if blocked (#1245).
 * @param {HTMLElement|null} btn
 * @param {string|HTMLElement} source
 * @param {object} [options]
 * @returns {Promise<{ok: boolean, method: string, permissionDenied: boolean, message: string}>}
 */
export async function copyWithFeedback(btn, source, options = {}) {
  const durationMs = typeof options.durationMs === "number" ? options.durationMs : 2000;
  const text = extractPlainText(source);
  const doc = (options.deps && options.deps.document) || (typeof document !== "undefined" ? document : null);

  if (!text) {
    const emptyMsg = "No text found to copy.";
    announceCopyStatus(emptyMsg, doc);
    if (typeof options.onError === "function") options.onError(emptyMsg, false);
    return { ok: false, method: "none", permissionDenied: false, message: emptyMsg };
  }

  const res = await writeToClipboard(text, options.deps || {});
  const successMsg = options.successMessage || "Copied to clipboard!";
  const failureMsg = res.permissionDenied
    ? (options.permissionDeniedMessage || "Clipboard permission denied. Select the text and press Ctrl+C (or Cmd+C) to copy manually.")
    : (options.errorMessage || "Could not access clipboard. Please select and copy the text manually.");

  const message = res.ok ? successMsg : failureMsg;

  if (btn) {
    if (btn._copyResetTimer) {
      clearTimeout(btn._copyResetTimer);
      btn._copyResetTimer = null;
    }
    const origHtml = btn.dataset && btn.dataset.copyOrigHtml !== undefined ? btn.dataset.copyOrigHtml : btn.innerHTML;
    const origTitle = btn.dataset && btn.dataset.copyOrigTitle !== undefined ? btn.dataset.copyOrigTitle : (btn.getAttribute("title") || "");
    const origAria = btn.dataset && btn.dataset.copyOrigAria !== undefined ? btn.dataset.copyOrigAria : (btn.getAttribute("aria-label") || "");
    if (btn.dataset) {
      btn.dataset.copyOrigHtml = origHtml;
      btn.dataset.copyOrigTitle = origTitle;
      btn.dataset.copyOrigAria = origAria;
      btn.dataset.copyState = res.ok ? "copied" : "error";
    }

    const hadLabelText = (btn.textContent || "").trim().length > 0;
    if (res.ok) {
      if (btn.classList) {
        btn.classList.remove("copy-error");
        btn.classList.add("copied");
      }
      btn.innerHTML = hadLabelText
        ? '<i class="fa-solid fa-check text-success me-1" aria-hidden="true"></i> Copied!'
        : '<i class="fa-solid fa-check text-success" aria-hidden="true"></i>';
      btn.setAttribute("title", successMsg);
      btn.setAttribute("aria-label", successMsg);
    } else {
      if (btn.classList) {
        btn.classList.remove("copied");
        btn.classList.add("copy-error");
      }
      btn.innerHTML = hadLabelText
        ? '<i class="fa-solid fa-triangle-exclamation text-danger me-1" aria-hidden="true"></i> Failed'
        : '<i class="fa-solid fa-triangle-exclamation text-danger" aria-hidden="true"></i>';
      btn.setAttribute("title", failureMsg);
      btn.setAttribute("aria-label", failureMsg);
    }

    const scheduleReset = options.setTimeoutFn || setTimeout;
    btn._copyResetTimer = scheduleReset(() => {
      btn.innerHTML = origHtml;
      if (btn.classList) btn.classList.remove("copied", "copy-error");
      if (origTitle) btn.setAttribute("title", origTitle);
      else if (typeof btn.removeAttribute === "function") btn.removeAttribute("title");
      if (origAria) btn.setAttribute("aria-label", origAria);
      else if (typeof btn.removeAttribute === "function") btn.removeAttribute("aria-label");
      if (btn.dataset) {
        delete btn.dataset.copyOrigHtml;
        delete btn.dataset.copyOrigTitle;
        delete btn.dataset.copyOrigAria;
        delete btn.dataset.copyState;
      }
      btn._copyResetTimer = null;
    }, durationMs);
  }

  announceCopyStatus(message, doc);
  if (res.ok) {
    if (typeof options.onSuccess === "function") options.onSuccess(message);
  } else if (typeof options.onError === "function") {
    options.onError(message, res.permissionDenied);
  }

  return { ok: res.ok, method: res.method, permissionDenied: res.permissionDenied, message };
}

export async function copyToClipboard(text) {
  const result = await writeToClipboard(text);
  return result.ok;
}

/**
 * Word and paragraph counter helpers.
 */
export function countParas(text) {
  if (!text || !text.trim()) return 0;
  return text.trim().split(/\n\s*\n+/).filter((p) => p.trim().length > 0).length;
}

export function countWords(text) {
  if (!text || !text.trim()) return 0;
  return (text.trim().match(/\S+/g) || []).length;
}

// Expose on window for backwards compatibility with inline scripts and legacy consumers
if (typeof window !== "undefined") {
  window.getCsrfToken = getCsrfToken;
  window.escapeHtml = escapeHtml;
  window.showToast = showToast;
  window.copyToClipboard = copyToClipboard;
  window.extractPlainText = extractPlainText;
  window.writeToClipboard = writeToClipboard;
  window.copyWithFeedback = copyWithFeedback;
  window.announceCopyStatus = announceCopyStatus;
}

