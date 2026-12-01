/**
 * Report a Problem (Client-Side Prefilled GitHub Issue Builder)
 * ==============================================================
 * Works 100% client-side with zero backend service required.
 * Collects ONLY safe diagnostic metadata:
 *   - App version
 *   - Browser / platform summary
 *   - Selected non-PII UI options (e.g. theme, target company/role)
 *   - Sanitized error message (scrubbed of emails, phones, keys)
 *
 * NEVER includes resume text, file names, or personal details.
 * Always shows the user an exact preview before opening the issue link.
 */
(function (root, factory) {
  if (typeof module !== "undefined" && module.exports) {
    module.exports = factory();
  } else {
    var api = factory();
    root.ReportProblem = api;
    if (typeof document !== "undefined") {
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", function () {
          api.initReportProblemUI();
        });
      } else {
        api.initReportProblemUI();
      }
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var DEFAULT_REPO_URL = "https://github.com/deepikagandla74/ai-campus-placement-agent";
  var DEFAULT_APP_VERSION = "1.0.0";

  /**
   * Scrubs accidental PII (emails, phone numbers, API keys) from any string
   * before placing it into a public issue URL.
   */
  function sanitizeText(value) {
    if (value === null || value === undefined) return "";
    var text = String(value).trim();
    if (!text) return "";

    // Scrub API keys / bearer tokens
    text = text.replace(/\bAIza[0-9A-Za-z\-_]{20,}\b/g, "[REDACTED_KEY]");
    text = text.replace(/\bsk-[A-Za-z0-9]{20,}\b/g, "[REDACTED_KEY]");
    text = text.replace(/\bgh[ps]_[A-Za-z0-9]{20,}\b/g, "[REDACTED_KEY]");
    text = text.replace(/\bgithub_pat_[A-Za-z0-9_]{20,}\b/g, "[REDACTED_KEY]");

    // Scrub email addresses
    text = text.replace(/\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g, "[REDACTED_EMAIL]");

    // Scrub phone-like digit sequences (10-13 digits with optional separators/country code)
    text = text.replace(/(?:\+?\d{1,3}[\s.-]?)?\(?\d{3,5}\)?(?:[\s.-]?\d{3,5}){1,2}\b/g, function (match) {
      var digits = match.replace(/\D/g, "");
      if (digits.length >= 10 && digits.length <= 13) {
        return "[REDACTED_PHONE]";
      }
      return match;
    });

    // Limit length so URL stays well within browser/GitHub limits
    if (text.length > 400) {
      text = text.slice(0, 397) + "...";
    }
    return text;
  }

  /**
   * Formats a concise, non-identifying browser string.
   */
  function detectBrowser(userAgent) {
    var ua = userAgent || (typeof navigator !== "undefined" ? navigator.userAgent : "");
    if (!ua) return "Unknown browser";

    var browser = "Unknown";
    if (/Edg\/([\d.]+)/.test(ua)) {
      browser = "Edge " + RegExp.$1.split(".")[0];
    } else if (/Chrome\/([\d.]+)/.test(ua) && !/Chromium/.test(ua)) {
      browser = "Chrome " + RegExp.$1.split(".")[0];
    } else if (/Firefox\/([\d.]+)/.test(ua)) {
      browser = "Firefox " + RegExp.$1.split(".")[0];
    } else if (/Safari\/([\d.]+)/.test(ua) && /Version\/([\d.]+)/.test(ua)) {
      browser = "Safari " + RegExp.$1.split(".")[0];
    }

    var os = "Unknown OS";
    if (/Windows NT/.test(ua)) os = "Windows";
    else if (/Mac OS X/.test(ua)) os = "macOS";
    else if (/Android/.test(ua)) os = "Android";
    else if (/iPhone|iPad/.test(ua)) os = "iOS";
    else if (/Linux/.test(ua)) os = "Linux";

    return browser + " on " + os;
  }

  /**
   * Collects safe, allowlisted UI options from the DOM without touching any
   * resume text, file inputs, or personal contact fields.
   */
  function collectSafeContextFromDOM() {
    var context = {
      appVersion: DEFAULT_APP_VERSION,
      browser: detectBrowser(),
      selectedOptions: {},
      errorMessage: "",
    };

    if (typeof document === "undefined") return context;

    var metaVersion = document.querySelector('meta[name="app-version"]');
    if (metaVersion && metaVersion.getAttribute("content")) {
      context.appVersion = sanitizeText(metaVersion.getAttribute("content"));
    } else if (typeof window !== "undefined" && window.APP_VERSION) {
      context.appVersion = sanitizeText(window.APP_VERSION);
    }

    // Selected theme
    var theme = document.documentElement.getAttribute("data-bs-theme");
    if (theme) {
      context.selectedOptions.theme = sanitizeText(theme);
    }

    // Current page path (pathname only, never query/hash)
    if (typeof window !== "undefined" && window.location && window.location.pathname) {
      context.selectedOptions.page = sanitizeText(window.location.pathname);
    }

    // Allowlisted non-PII select/option controls
    var allowlistedSelectors = [
      { key: "target_company", selector: "#companySelect, select[name='company_name']" },
      { key: "target_role", selector: "#roleSelect, #targetRoleSelect, select[name='target_role']" },
      { key: "template", selector: "#templateSelect, select[name='template']" },
      { key: "difficulty", selector: "#difficultySelect, select[name='difficulty']" },
    ];

    allowlistedSelectors.forEach(function (item) {
      var el = document.querySelector(item.selector);
      if (el && el.value && String(el.value).trim()) {
        context.selectedOptions[item.key] = sanitizeText(el.value);
      }
    });

    // Visible error message or reference ID (never resume inputs)
    var errRef = document.getElementById("errorRefCode");
    if (errRef && errRef.textContent) {
      context.errorMessage = "Error Reference: " + sanitizeText(errRef.textContent);
    } else {
      var alertEl = document.querySelector(".alert-danger:not(.d-none)");
      if (alertEl && alertEl.textContent) {
        context.errorMessage = sanitizeText(alertEl.textContent.replace(/\s+/g, " "));
      }
    }

    return context;
  }

  /**
   * Builds the exact issue title, body, and prefilled GitHub new-issue URL.
   * Deliberately ignores any `resumeText` or personal fields if passed.
   */
  function buildIssueReport(input) {
    var opts = input || {};
    var repoUrl = (opts.repoUrl || DEFAULT_REPO_URL).replace(/\/+$/, "");
    var appVersion = sanitizeText(opts.appVersion || DEFAULT_APP_VERSION) || DEFAULT_APP_VERSION;
    var browser = sanitizeText(opts.browser || detectBrowser()) || "Unknown browser";
    var errorMessage = sanitizeText(opts.errorMessage || "") || "No error message captured";

    var safeOptions = {};
    if (opts.selectedOptions && typeof opts.selectedOptions === "object") {
      Object.keys(opts.selectedOptions).forEach(function (k) {
        var lowerK = k.toLowerCase();
        // Hard blocklist for any accidental personal/resume keys
        if (
          lowerK.indexOf("resume") !== -1 ||
          lowerK.indexOf("email") !== -1 ||
          lowerK.indexOf("phone") !== -1 ||
          lowerK.indexOf("name") !== -1 ||
          lowerK.indexOf("address") !== -1
        ) {
          return;
        }
        var val = sanitizeText(opts.selectedOptions[k]);
        if (val) {
          safeOptions[sanitizeText(k)] = val;
        }
      });
    }

    var optionsLines = Object.keys(safeOptions).map(function (k) {
      return "- **" + k + "**: " + safeOptions[k];
    });
    if (optionsLines.length === 0) {
      optionsLines.push("- None");
    }

    var title = "Bug report: " + (errorMessage !== "No error message captured" ? errorMessage.slice(0, 72) : "Unexpected issue (v" + appVersion + ")");

    var body = [
      "## Environment",
      "- **App Version**: " + appVersion,
      "- **Browser**: " + browser,
      "",
      "## Selected Options",
      optionsLines.join("\n"),
      "",
      "## Error Message",
      "```",
      errorMessage,
      "```",
      "",
      "## Steps to Reproduce",
      "1. ",
      "2. ",
      "",
      "_Note: Resume content and personal details are intentionally excluded._",
    ].join("\n");

    var params = new URLSearchParams();
    params.set("title", title);
    params.set("body", body);
    params.set("labels", "bug");

    var url = repoUrl + "/issues/new?" + params.toString();

    return {
      title: title,
      body: body,
      url: url,
      metadata: {
        appVersion: appVersion,
        browser: browser,
        selectedOptions: safeOptions,
        errorMessage: errorMessage,
      },
    };
  }

  function ensureModalExists() {
    if (typeof document === "undefined") return null;
    var existing = document.getElementById("reportProblemModal");
    if (existing) return existing;

    var wrapper = document.createElement("div");
    wrapper.innerHTML =
      '<div class="modal fade" id="reportProblemModal" tabindex="-1" aria-labelledby="reportProblemModalLabel" aria-hidden="true">' +
      '  <div class="modal-dialog modal-dialog-centered modal-lg">' +
      '    <div class="modal-content rounded-4 border-0 shadow">' +
      '      <div class="modal-header">' +
      '        <h5 class="modal-title fw-bold" id="reportProblemModalLabel">' +
      '          <i class="fa-solid fa-bug text-danger me-2"></i>Report a Problem' +
      "        </h5>" +
      '        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>' +
      "      </div>" +
      '      <div class="modal-body">' +
      '        <div class="alert alert-info small mb-3" role="note">' +
      '          <i class="fa-solid fa-shield-halved me-1"></i>' +
      "          <strong>Privacy check:</strong> Below is the exact information that will be included in the prefilled GitHub issue. " +
      "Your resume text and personal details are <strong>never</strong> included." +
      "        </div>" +
      '        <div class="mb-2 small text-secondary"><strong>Issue Title:</strong> <span id="reportProblemTitlePreview"></span></div>' +
      '        <label for="reportProblemPreview" class="form-label small fw-semibold">Exact Issue Body Preview</label>' +
      '        <textarea id="reportProblemPreview" class="form-control font-monospace small" rows="11" readonly></textarea>' +
      "      </div>" +
      '      <div class="modal-footer d-flex justify-content-between">' +
      '        <button type="button" class="btn btn-outline-secondary btn-sm" id="btnCopyReportDetails">' +
      '          <i class="fa-regular fa-copy me-1"></i>Copy Details' +
      "        </button>" +
      '        <div class="d-flex gap-2">' +
      '          <button type="button" class="btn btn-secondary btn-sm" data-bs-dismiss="modal">Cancel</button>' +
      '          <a id="reportProblemContinueLink" href="#" target="_blank" rel="noopener noreferrer" class="btn btn-danger btn-sm">' +
      '            <i class="fa-brands fa-github me-1"></i>Continue to GitHub Issue' +
      "          </a>" +
      "        </div>" +
      "      </div>" +
      "    </div>" +
      "  </div>" +
      "</div>";

    document.body.appendChild(wrapper.firstElementChild);
    return document.getElementById("reportProblemModal");
  }

  function openReportProblemModal(customError) {
    if (typeof document === "undefined") return null;
    var modalEl = ensureModalExists();
    var ctx = collectSafeContextFromDOM();
    if (customError) {
      ctx.errorMessage = sanitizeText(customError);
    }

    var report = buildIssueReport(ctx);

    var titleEl = document.getElementById("reportProblemTitlePreview");
    var previewEl = document.getElementById("reportProblemPreview");
    var linkEl = document.getElementById("reportProblemContinueLink");
    var copyBtn = document.getElementById("btnCopyReportDetails");

    if (titleEl) titleEl.textContent = report.title;
    if (previewEl) previewEl.value = report.body;
    if (linkEl) linkEl.setAttribute("href", report.url);

    if (copyBtn) {
      copyBtn.onclick = function () {
        var text = "Title: " + report.title + "\n\n" + report.body;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text);
        }
        copyBtn.textContent = "Copied!";
        setTimeout(function () {
          copyBtn.innerHTML = '<i class="fa-regular fa-copy me-1"></i>Copy Details';
        }, 2000);
      };
    }

    if (typeof bootstrap !== "undefined" && bootstrap.Modal) {
      bootstrap.Modal.getOrCreateInstance(modalEl).show();
    } else {
      modalEl.classList.add("show");
      modalEl.style.display = "block";
    }

    return report;
  }

  function initReportProblemUI() {
    if (typeof document === "undefined") return;
    document.addEventListener("click", function (e) {
      var trigger = e.target.closest("#btnReportProblem, [data-action='report-problem']");
      if (trigger) {
        e.preventDefault();
        openReportProblemModal(trigger.getAttribute("data-error") || "");
      }
    });
  }

  return {
    DEFAULT_REPO_URL: DEFAULT_REPO_URL,
    DEFAULT_APP_VERSION: DEFAULT_APP_VERSION,
    sanitizeText: sanitizeText,
    detectBrowser: detectBrowser,
    collectSafeContextFromDOM: collectSafeContextFromDOM,
    buildIssueReport: buildIssueReport,
    openReportProblemModal: openReportProblemModal,
    initReportProblemUI: initReportProblemUI,
  };
});
