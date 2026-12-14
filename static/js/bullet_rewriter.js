document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("bulletRewriterForm");
    const textarea = document.getElementById("draftBulletsTextarea");
    const domainSelect = document.getElementById("bulletDomainFocus");
    const alertBanner = document.getElementById("rewriterAlertBanner");
    const resultsSection = document.getElementById("bulletResultsSection");
    const cardsContainer = document.getElementById("bulletAnalysisCardsContainer");
    const exportBtn = document.getElementById("btnExportBulletsMd");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function escapeHtml(val) {
        const div = document.createElement("div");
        div.textContent = val == null ? "" : String(val);
        return div.innerHTML;
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    async function copyText(text, btnEl, successLabel) {
        const clean = text == null ? "" : String(text).trim();
        if (!clean) return;
        let permissionDenied = false;
        let copied = false;

        if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
            try {
                await navigator.clipboard.writeText(clean);
                copied = true;
            } catch (err) {
                const name = String((err && err.name) || "");
                const msg = String((err && err.message) || "");
                permissionDenied = name === "NotAllowedError" || name === "SecurityError" || /permission|denied|notallowed/i.test(msg);
            }
        }

        if (!copied) {
            let helper = null;
            try {
                helper = document.createElement("textarea");
                helper.value = clean;
                helper.setAttribute("readonly", "");
                helper.style.position = "fixed";
                helper.style.left = "-9999px";
                document.body.appendChild(helper);
                helper.select();
                copied = Boolean(document.execCommand("copy"));
            } catch (_fallbackErr) {
                copied = false;
            } finally {
                if (helper && helper.parentNode) {
                    helper.parentNode.removeChild(helper);
                }
            }
        }

        if (copied) {
            const origText = btnEl.textContent;
            const origAria = btnEl.getAttribute("aria-label") || "";
            btnEl.textContent = successLabel;
            btnEl.setAttribute("aria-label", `${successLabel} Copied to clipboard.`);
            showBanner("success", "Rewritten bullet copied to clipboard.");
            setTimeout(() => {
                btnEl.textContent = origText;
                if (origAria) btnEl.setAttribute("aria-label", origAria);
                else btnEl.removeAttribute("aria-label");
            }, 2000);
        } else {
            showBanner(
                "danger",
                permissionDenied
                    ? "Clipboard permission denied. Select the rewritten bullet and press Ctrl+C (or Cmd+C) to copy manually."
                    : "Could not access clipboard. Please select and copy manually."
            );
        }
    }

    function renderComparisonCards(payload) {
        if (!resultsSection || !cardsContainer) return;

        resultsSection.classList.remove("d-none");
        document.getElementById("statAvgImpactScore").textContent = `${report.average_impact_score} / 100`;
        document.getElementById("statWeakVerbCount").textContent = String(report.weak_verb_count);
        document.getElementById("statUnquantifiedCount").textContent = String(report.unquantified_count);

        cardsContainer.innerHTML = (report.bullets || [])
            .map((item, idx) => {
                const weakBadge = item.detected_weak_phrase
                    ? `<span class="badge bg-warning text-dark">Weak Verb: "${escapeHtml(item.detected_weak_phrase)}"</span>`
                    : '<span class="badge bg-success">Strong Action Verb</span>';

                const metricBadges = [
                    `<span class="badge ${item.metrics_detected.latency ? "bg-success" : "bg-light text-dark border"}">Latency: ${item.metrics_detected.latency ? "Present" : "Missing"
                    }</span>`,
                    `<span class="badge ${item.metrics_detected.scale ? "bg-success" : "bg-light text-dark border"}">Scale: ${item.metrics_detected.scale ? "Present" : "Missing"
                    }</span>`,
                    `<span class="badge ${item.metrics_detected.accuracy_or_pct ? "bg-success" : "bg-light text-dark border"
                    }">Accuracy/%: ${item.metrics_detected.accuracy_or_pct ? "Present" : "Missing"}</span>`,
                ].join(" ");

                const verbPills = (item.suggested_verbs || [])
                    .map((v) => `<span class="badge bg-primary">${escapeHtml(v)}</span>`)
                    .join(" ");

                const missingPromptsHtml = (item.missing_metric_prompts || []).length
                    ? `<div class="alert alert-warning py-2 px-3 small mb-3">
               <strong>Metric Prompts to Strengthen Impact:</strong>
               <ul class="mb-0 ps-3 mt-1">
                 ${item.missing_metric_prompts.map((p) => `<li>${escapeHtml(p)}</li>`).join("")}
               </ul>
             </div>`
                    : "";

                const xyzHtml = (item.xyz_rewrites || [])
                    .map(
                        (rw) => `
            <div class="border rounded p-2 bg-body-tertiary">
              <div class="d-flex justify-content-between align-items-center gap-2 mb-1">
                <span class="small fw-bold text-primary">${escapeHtml(rw.focus)}</span>
                <button
                  type="button"
                  class="btn btn-outline-primary btn-sm py-0 px-2 btn-copy-xyz-bullet"
                  data-bullet="${escapeHtml(rw.rewritten_bullet)}">
                  Copy XYZ Template
                </button>
              </div>
              <div class="small font-monospace mb-1">${escapeHtml(rw.rewritten_bullet)}</div>
              <div class="text-muted" style="font-size: 0.78rem;">
                <em>Example:</em> ${escapeHtml(rw.reference_example)}
              </div>
            </div>`
                    )
                    .join("");

                return `
          <article class="card shadow-sm">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <div>
                <strong>Bullet #${idx + 1}</strong> •
                <span class="badge bg-secondary">Impact Score: ${item.impact_score}/100</span>
                ${weakBadge}
              </div>
              <button
                type="button"
                class="btn btn-outline-primary btn-sm btn-copy-single-bullet"
                data-idx="${idx}"
                aria-label="Copy rewritten bullet #${idx + 1}">
                Copy Rewritten Bullet
              </button>
            </div>
            <div class="card-body">
              <div class="p-2 rounded border bg-light font-monospace small mb-3">
                ${escapeHtml(item.original_bullet)}
              </div>

              <div class="mb-3 small">
                <strong>Recommended Action Verbs:</strong> ${verbPills}
              </div>

              ${missingPromptsHtml}

              <div class="small fw-bold mb-2">XYZ-Formula Rewrite Templates (Accomplished [X] as measured by [Y], by doing [Z]):</div>
              <div class="vstack gap-2">${xyzHtml}</div>
            </div>
          </article>`;
            })
            .join("");
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const bullets_text = textarea ? textarea.value : "";
            const domain_focus = domainSelect ? domainSelect.value : "architecture_systems";

            const resp = await fetch("/api/bullet-rewriter/analyze", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ bullets_text, domain_focus }),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not analyze resume bullets.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            renderBulletAnalysis(data);
        });
    }

    document.addEventListener("click", async (e) => {
        const copyBtn = e.target.closest(".btn-copy-xyz-bullet");
        if (!copyBtn) return;
        const text = copyBtn.dataset.bullet || "";
        if (!text) return;

        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
            }
            const orig = copyBtn.textContent;
            copyBtn.textContent = "Copied!";
            setTimeout(() => {
                copyBtn.textContent = orig;
            }, 1600);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard.");
        }
    });

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const bullets_text = textarea ? textarea.value : "";
            const domain_focus = domainSelect ? domainSelect.value : "architecture_systems";

            const resp = await fetch("/api/bullet-rewriter/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ bullets_text, domain_focus }),
            });

            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                showBanner("danger", err.message || "Enter at least one bullet point before exporting.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "polished_resume_bullets.md";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
