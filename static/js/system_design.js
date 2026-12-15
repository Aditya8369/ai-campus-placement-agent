document.addEventListener("DOMContentLoaded", () => {
    const promptSelect = document.getElementById("sdPromptSelect");
    const evaluateBtn = document.getElementById("btnEvaluateDesign");
    const exportBtn = document.getElementById("btnExportDesignMarkdown");
    const toggleRefBtn = document.getElementById("btnToggleReferenceNotes");
    const alertBanner = document.getElementById("sdAlertBanner");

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

    function collectPayload() {
        const checked_rubric_ids = Array.from(
            document.querySelectorAll(".sd-rubric-checkbox:checked")
        ).map((cb) => cb.value);

        return {
            prompt_id: promptSelect ? promptSelect.value : "url_shortener",
            sections: {
                api_contracts: document.getElementById("sdApiContracts")?.value || "",
                data_model: document.getElementById("sdDataModel")?.value || "",
                architecture_scaling: document.getElementById("sdArchScaling")?.value || "",
                tradeoffs_bottlenecks: document.getElementById("sdTradeoffs")?.value || "",
            },
            checked_rubric_ids,
        };
    }

    function renderPromptMetadata(prompt) {
        if (!prompt) return;
        document.getElementById("sdDesignTypeBadge").textContent = prompt.design_type;
        document.getElementById("sdPromptTitle").textContent = prompt.title;
        document.getElementById("sdDifficultyBadge").textContent = `${prompt.difficulty} • ${prompt.time_budget_minutes} mins`;
        document.getElementById("sdProblemStatement").textContent = prompt.problem_statement;

        const reqList = document.getElementById("sdFunctionalReqsList");
        if (reqList) {
            reqList.innerHTML = (prompt.functional_requirements || [])
                .map((r) => `<li>${escapeHtml(r)}</li>`)
                .join("");
        }

        const scaleList = document.getElementById("sdScaleConstraintsList");
        if (scaleList) {
            scaleList.innerHTML = (prompt.scale_constraints || [])
                .map((s) => `<li>${escapeHtml(s)}</li>`)
                .join("");
        }

        const rubricContainer = document.getElementById("sdRubricItemsContainer");
        if (rubricContainer) {
            rubricContainer.innerHTML = (prompt.rubric_items || [])
                .map(
                    (item) => `
          <div class="border rounded p-2 bg-body-tertiary sd-rubric-card" data-rubric-id="${escapeHtml(item.id)}">
            <div class="form-check mb-1">
              <input
                class="form-check-input sd-rubric-checkbox"
                type="checkbox"
                id="rub-${escapeHtml(item.id)}"
                value="${escapeHtml(item.id)}">
              <label class="form-check-label small fw-bold" for="rub-${escapeHtml(item.id)}">
                ${escapeHtml(item.label)}
              </label>
            </div>
            <div class="small text-muted ps-4">${escapeHtml(item.guidance)}</div>
          </div>`
                )
                .join("");
        }

        const refText = document.getElementById("sdReferenceNotesText");
        const refPlaceholder = document.getElementById("sdReferencePlaceholder");
        if (refText) {
            refText.textContent = prompt.reference_notes || "";
            refText.classList.add("d-none");
        }
        if (refPlaceholder) refPlaceholder.classList.remove("d-none");

        document.getElementById("sdReadinessScoreBadge").textContent = "0% Ready";
        document.getElementById("sdReadinessScoreBadge").className = "badge bg-secondary fs-6";
        document.getElementById("sdVerdictBanner").textContent =
            "Write scratchpad notes or check rubric milestones as you cover them.";
    }

    async function evaluateBlueprint() {
        const payload = collectPayload();
        const resp = await fetch("/api/system-design/evaluate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(payload),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not evaluate design blueprint.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        const ev = data.evaluation;
        const scoreBadge = document.getElementById("sdReadinessScoreBadge");
        if (scoreBadge) {
            scoreBadge.textContent = `${ev.readiness_score_pct}% Ready`;
            scoreBadge.className = `badge ${ev.readiness_score_pct >= 80 ? "bg-success" : "bg-primary"
                } fs-6`;
        }
        const verdictEl = document.getElementById("sdVerdictBanner");
        if (verdictEl) {
            verdictEl.textContent = `${ev.verdict} (${ev.covered_rubric_count}/${ev.total_rubric_count} pillars covered)`;
        }

        (ev.rubric_results || []).forEach((r) => {
            const card = document.querySelector(`.sd-rubric-card[data-rubric-id="${r.id}"]`);
            if (!card) return;
            card.classList.remove("border-success", "border-warning");
            card.classList.add(r.is_covered ? "border-success" : "border-warning");
        });
    }

    if (promptSelect) {
        promptSelect.addEventListener("change", async () => {
            const pid = promptSelect.value;
            const resp = await fetch(`/api/system-design/prompts?prompt_id=${encodeURIComponent(pid)}`);
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderPromptMetadata(data.prompt);
            }
        });
    }

    if (evaluateBtn) {
        evaluateBtn.addEventListener("click", evaluateBlueprint);
    }

    if (toggleRefBtn) {
        toggleRefBtn.addEventListener("click", () => {
            const refText = document.getElementById("sdReferenceNotesText");
            const refPlaceholder = document.getElementById("sdReferencePlaceholder");
            if (!refText || !refPlaceholder) return;
            const isHidden = refText.classList.contains("d-none");
            refText.classList.toggle("d-none", !isHidden);
            refPlaceholder.classList.toggle("d-none", isHidden);
        });
    }

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const payload = collectPayload();
            const resp = await fetch("/api/system-design/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });

            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                showBanner("danger", err.message || "Fill in notes or check a rubric item before exporting.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `${payload.prompt_id}_Blueprint.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
