document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("bulletRewriterForm");
    const rewriteBtn = document.getElementById("btnRewriteBullets");
    const alertBanner = document.getElementById("rewriterAlertBanner");
    const resultsSection = document.getElementById("beforeAfterResultsSection");
    const summaryText = document.getElementById("rewriterSummaryText");
    const verbsBar = document.getElementById("suggestedVerbsBar");
    const cardsContainer = document.getElementById("beforeAfterCardsContainer");
    const copyAllBtn = document.getElementById("btnCopyAllRewrites");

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
        if (!text || !text.trim()) return;
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
            } else {
                const helper = document.createElement("textarea");
                helper.value = text;
                document.body.appendChild(helper);
                helper.select();
                document.execCommand("copy");
                document.body.removeChild(helper);
            }
            const orig = btnEl.textContent;
            btnEl.textContent = successLabel;
            setTimeout(() => {
                btnEl.textContent = orig;
            }, 1600);
        } catch (err) {
            showBanner("danger", "Could not access clipboard. Please copy manually.");
        }
    }

    function renderComparisonCards(payload) {
        if (!resultsSection || !cardsContainer) return;

        resultsSection.classList.remove("d-none");
        if (summaryText) {
            summaryText.textContent = `Domain: ${payload.domain_label} • ${payload.weak_bullets_flagged} of ${payload.total_bullets} bullet(s) flagged for weak phrasing or missing metrics.`;
        }

        if (verbsBar && Array.isArray(payload.suggested_verbs)) {
            const chips = payload.suggested_verbs
                .map((v) => `<span class="badge bg-secondary me-1">${escapeHtml(v)}</span>`)
                .join("");
            verbsBar.innerHTML = `<strong>Recommended Domain Action Verbs:</strong> ${chips}`;
        }

        cardsContainer.innerHTML = (payload.results || [])
            .map((item, idx) => {
                const flags = (item.diagnostics && item.diagnostics.flags) || [];
                const flagsHtml = flags.length
                    ? flags
                        .map(
                            (f) =>
                                `<span class="badge bg-warning text-dark me-1" title="${escapeHtml(f.reason)}">${escapeHtml(
                                    f.phrase
                                )}</span>`
                        )
                        .join("")
                    : '<span class="badge bg-success">Strong Phrasing</span>';

                const verbOptions = (item.suggested_verbs || [])
                    .map(
                        (v) =>
                            `<button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2 btn-swap-verb" data-idx="${idx}" data-verb="${escapeHtml(
                                v
                            )}">${escapeHtml(v)}</button>`
                    )
                    .join(" ");

                return `
          <article class="card shadow-sm">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <div class="d-flex flex-wrap align-items-center gap-1">
                <span class="fw-bold small me-2">Bullet #${idx + 1}</span>
                ${flagsHtml}
              </div>
              <button
                type="button"
                class="btn btn-outline-primary btn-sm btn-copy-single-bullet"
                data-idx="${idx}">
                Copy Rewritten Bullet
              </button>
            </div>
            <div class="card-body">
              <div class="row g-3">
                <div class="col-md-6">
                  <div class="p-3 rounded border bg-danger-subtle h-100">
                    <div class="small text-uppercase fw-bold text-danger mb-1">Before (Original)</div>
                    <p class="mb-0 small">${escapeHtml(item.original)}</p>
                  </div>
                </div>
                <div class="col-md-6">
                  <div class="p-3 rounded border bg-success-subtle h-100 d-flex flex-column">
                    <label for="rewrittenBulletInput-${idx}" class="small text-uppercase fw-bold text-success mb-1">
                      After (Editable — Fill Bracketed Metrics)
                    </label>
                    <textarea
                      class="form-control form-control-sm rewritten-bullet-editor flex-grow-1"
                      id="rewrittenBulletInput-${idx}"
                      rows="3">${escapeHtml(item.rewritten)}</textarea>
                  </div>
                </div>
              </div>
              <div class="mt-2 pt-2 border-top d-flex flex-wrap align-items-center gap-1">
                <span class="small text-muted me-1">Swap opener verb:</span>
                ${verbOptions}
              </div>
            </div>
          </article>`;
            })
            .join("");
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const bullets = document.getElementById("rawBulletsTextarea")?.value || "";
            const domain = document.getElementById("bulletDomainSelect")?.value || "general_sde";

            rewriteBtn.disabled = true;
            const origLabel = rewriteBtn.textContent;
            rewriteBtn.textContent = "Rewriting...";

            try {
                const resp = await fetch("/api/bullets/rewrite", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify({ bullets, domain }),
                });
                const data = await resp.json();
                if (!resp.ok || !data.success) {
                    showBanner("danger", data.message || "Could not rewrite bullet points.");
                    return;
                }

                if (alertBanner) alertBanner.classList.add("d-none");
                renderComparisonCards(data);
                resultsSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
            } catch (err) {
                showBanner("danger", "Network error while rewriting bullets.");
            } finally {
                rewriteBtn.disabled = false;
                rewriteBtn.textContent = origLabel;
            }
        });
    }

    if (cardsContainer) {
        cardsContainer.addEventListener("click", (e) => {
            const copyBtn = e.target.closest(".btn-copy-single-bullet");
            if (copyBtn) {
                const idx = copyBtn.dataset.idx;
                const editor = document.getElementById(`rewrittenBulletInput-${idx}`);
                if (editor) {
                    copyText(editor.value, copyBtn, "Copied!");
                }
                return;
            }

            const swapBtn = e.target.closest(".btn-swap-verb");
            if (swapBtn) {
                const idx = swapBtn.dataset.idx;
                const newVerb = swapBtn.dataset.verb;
                const editor = document.getElementById(`rewrittenBulletInput-${idx}`);
                if (editor && editor.value.trim()) {
                    const words = editor.value.trim().split(/\s+/);
                    words[0] = newVerb;
                    editor.value = words.join(" ");
                }
            }
        });
    }

    if (copyAllBtn) {
        copyAllBtn.addEventListener("click", () => {
            const editors = Array.from(document.querySelectorAll(".rewritten-bullet-editor"));
            const combined = editors
                .map((el) => el.value.trim())
                .filter(Boolean)
                .map((line) => `- ${line}`)
                .join("\n");
            copyText(combined, copyAllBtn, "Copied All!");
        });
    }
});