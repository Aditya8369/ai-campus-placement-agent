document.addEventListener("DOMContentLoaded", () => {
    const initialEl = document.getElementById("initialEdgeSuiteData");
    let activeSuite = initialEl ? JSON.parse(initialEl.textContent) : null;

    const dsSelect = document.getElementById("edgeDsSelect");
    const checklistContainer = document.getElementById("edgeBoundaryChecklistContainer");
    const checklistBadge = document.getElementById("edgeChecklistProgressBadge");
    const vectorsContainer = document.getElementById("edgeTestVectorsContainer");
    const vectorsHeading = document.getElementById("edgeVectorsHeading");
    const vectorsCountBadge = document.getElementById("edgeVectorsCountBadge");
    const copyAllBtn = document.getElementById("btnCopyAllTestVectors");
    const exportMdBtn = document.getElementById("btnExportEdgeCasesMd");
    const alertBanner = document.getElementById("edgeLabAlertBanner");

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

    function updateChecklistCounter() {
        const all = document.querySelectorAll(".edge-verify-checkbox");
        const checked = document.querySelectorAll(".edge-verify-checkbox:checked");
        if (checklistBadge) {
            checklistBadge.textContent = `${checked.length} / ${all.length} Verified`;
            checklistBadge.className =
                all.length > 0 && checked.length === all.length ? "badge bg-success" : "badge bg-secondary";
        }
    }

    function collectFilterPayload() {
        return {
            data_structure: dsSelect ? dsSelect.value : "arrays",
            allow_empty: Boolean(document.getElementById("chkAllowEmpty")?.checked),
            allow_negatives: Boolean(document.getElementById("chkAllowNegatives")?.checked),
            allow_duplicates: Boolean(document.getElementById("chkAllowDuplicates")?.checked),
            include_large_scale: Boolean(document.getElementById("chkIncludeScale")?.checked),
        };
    }

    function renderSuite(suite) {
        if (!suite) return;
        activeSuite = suite;

        if (vectorsHeading) {
            vectorsHeading.textContent = `3. Copy-Paste Test Vectors (${suite.label})`;
        }
        if (vectorsCountBadge) {
            vectorsCountBadge.textContent = `${suite.vector_count} Cases`;
        }

        if (checklistContainer) {
            checklistContainer.innerHTML = (suite.checklist_items || [])
                .map(
                    (item) => `
          <div class="form-check border rounded p-2 ps-4 bg-body-tertiary">
            <input class="form-check-input edge-verify-checkbox" type="checkbox" id="chk-${escapeHtml(
                        item.id
                    )}">
            <label class="form-check-label small" for="chk-${escapeHtml(item.id)}">
              <strong class="d-block">${escapeHtml(item.rule)}</strong>
              <span class="text-muted">${escapeHtml(item.pitfall)}</span>
            </label>
          </div>`
                )
                .join("");
        }

        if (vectorsContainer) {
            vectorsContainer.innerHTML = (suite.test_vectors || [])
                .map(
                    (vec, idx) => `
          <div class="border rounded p-3 bg-body-tertiary">
            <div class="d-flex justify-content-between align-items-center gap-2 mb-1">
              <strong class="small text-primary">${idx + 1}. ${escapeHtml(vec.label)}</strong>
              <button
                type="button"
                class="btn btn-outline-primary btn-sm py-0 px-2 btn-copy-edge-vector"
                data-vector="${escapeHtml(vec.input_vector)}">
                Copy Input
              </button>
            </div>
            <div class="small text-muted mb-2">${escapeHtml(vec.why_it_breaks)}</div>
            <pre class="bg-dark text-light rounded p-2 font-monospace small mb-0"><code>${escapeHtml(
                        vec.input_vector
                    )}</code></pre>
          </div>`
                )
                .join("");
        }

        updateChecklistCounter();
    }

    async function refreshSuite() {
        const resp = await fetch("/api/edge-case-lab/generate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(collectFilterPayload()),
        });
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderSuite(data.suite);
        }
    }

    if (dsSelect) dsSelect.addEventListener("change", refreshSuite);
    document.querySelectorAll(".edge-constraint-toggle").forEach((el) => {
        el.addEventListener("change", refreshSuite);
    });

    if (checklistContainer) {
        checklistContainer.addEventListener("change", updateChecklistCounter);
    }

    document.addEventListener("click", async (e) => {
        const btn = e.target.closest(".btn-copy-edge-vector");
        if (!btn) return;
        const text = btn.dataset.vector || "";
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
            }
            const orig = btn.textContent;
            btn.textContent = "Copied!";
            setTimeout(() => {
                btn.textContent = orig;
            }, 1500);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard.");
        }
    });

    if (copyAllBtn) {
        copyAllBtn.addEventListener("click", async () => {
            if (!activeSuite || !activeSuite.copy_all_vectors_text) return;
            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(activeSuite.copy_all_vectors_text);
                }
                const orig = copyAllBtn.textContent;
                copyAllBtn.textContent = "Copied All Cases!";
                setTimeout(() => {
                    copyAllBtn.textContent = orig;
                }, 1600);
            } catch (err) {
                showBanner("danger", "Unable to access clipboard.");
            }
        });
    }

    if (exportMdBtn) {
        exportMdBtn.addEventListener("click", async () => {
            const payload = collectFilterPayload();
            const resp = await fetch("/api/edge-case-lab/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            if (!resp.ok) return;

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `${payload.data_structure}_OA_Edge_Cases.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }

    updateChecklistCounter();
});
