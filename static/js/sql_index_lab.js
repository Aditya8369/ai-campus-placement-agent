document.addEventListener("DOMContentLoaded", () => {
    const scenarioSelect = document.getElementById("sqlScenarioSelect");
    const form = document.getElementById("sqlIndexTuningForm");
    const ddlInput = document.getElementById("sqlIndexDdlInput");
    const hintBtn = document.getElementById("btnToggleSqlHint");
    const hintBanner = document.getElementById("sqlHintBanner");
    const alertBanner = document.getElementById("sqlLabAlertBanner");
    const planSection = document.getElementById("sqlPlanComparisonSection");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function escapeHtml(val) {
        const div = document.createElement("div");
        div.textContent = val == null ? "" : String(val);
        return div.innerHTML;
    }

    function showError(msg) {
        if (!alertBanner) return;
        alertBanner.textContent = msg;
        alertBanner.classList.remove("d-none");
    }

    function hideError() {
        if (alertBanner) alertBanner.classList.add("d-none");
    }

    function renderPlanSteps(planObj) {
        const steps = (planObj && planObj.steps) || [];
        if (!steps.length) {
            return '<p class="small text-muted mb-0">No execution plan steps returned.</p>';
        }
        return `
      <ul class="list-group list-group-flush small font-monospace mb-2">
        ${steps
                .map((st) => {
                    const isIndex = st.operation_type.includes("INDEX");
                    const badgeCls = isIndex ? "bg-success" : "bg-danger";
                    return `
              <li class="list-group-item px-0">
                <span class="badge ${badgeCls} me-1">${escapeHtml(st.operation_type)}</span>
                <span>${escapeHtml(st.detail)}</span>
              </li>`;
                })
                .join("")}
      </ul>
      <div class="small text-muted">
        Rows returned: <strong>${planObj.returned_row_count}</strong> •
        In-memory execution: <strong>${planObj.execution_ms} ms</strong>
      </div>`;
    }

    if (scenarioSelect) {
        scenarioSelect.addEventListener("change", async () => {
            const sid = scenarioSelect.value;
            const resp = await fetch(`/api/sql-index-lab/scenarios?scenario_id=${encodeURIComponent(sid)}`);
            const data = await resp.json();
            if (resp.ok && data.success && data.scenario) {
                const sc = data.scenario;
                document.getElementById("sqlScenarioTitle").textContent = sc.title;
                document.getElementById("sqlScenarioCategory").textContent = sc.category;
                document.getElementById("sqlScenarioDifficulty").textContent = sc.difficulty;
                document.getElementById("sqlProblemContext").textContent = sc.problem_context;
                document.getElementById("sqlSchemaCodePre").textContent = sc.schema_sql;
                document.getElementById("sqlTargetQueryPre").textContent = sc.target_query;
                document.getElementById("sqlHintText").textContent = sc.hint || "";

                if (hintBanner) hintBanner.classList.add("d-none");
                if (planSection) planSection.classList.add("d-none");
                if (ddlInput) ddlInput.value = "";
                hideError();
            }
        });
    }

    if (hintBtn && hintBanner) {
        hintBtn.addEventListener("click", () => {
            hintBanner.classList.toggle("d-none");
        });
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const scenario_id = scenarioSelect ? scenarioSelect.value : "composite_equality_range";
            const index_ddl = ddlInput ? ddlInput.value : "";

            const resp = await fetch("/api/sql-index-lab/analyze", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ scenario_id, index_ddl }),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showError(data.message || "Could not analyze SQL index DDL.");
                return;
            }

            hideError();
            const rep = data.report;
            if (planSection) planSection.classList.remove("d-none");

            const verdictBanner = document.getElementById("sqlVerdictBanner");
            if (verdictBanner) {
                verdictBanner.className = `alert ${rep.optimal ? "alert-success" : rep.after_plan.uses_index ? "alert-warning" : "alert-danger"
                    } mb-0`;
                verdictBanner.innerHTML = `<strong>${escapeHtml(rep.verdict_badge)}:</strong> ${escapeHtml(
                    rep.feedback
                )}`;
            }

            const beforeBadge = document.getElementById("beforePlanOpBadge");
            if (beforeBadge) {
                beforeBadge.textContent = rep.before_plan.has_full_scan ? "SCAN" : "INDEX";
            }

            const afterBadge = document.getElementById("afterPlanOpBadge");
            if (afterBadge) {
                afterBadge.textContent = rep.after_plan.uses_covering_index
                    ? "SEARCH USING COVERING INDEX"
                    : rep.after_plan.uses_index
                        ? "SEARCH USING INDEX"
                        : "SCAN";
                afterBadge.className = `badge ${rep.after_plan.uses_index ? "bg-success" : "bg-danger"}`;
            }

            document.getElementById("beforePlanDetailsBody").innerHTML = renderPlanSteps(rep.before_plan);
            document.getElementById("afterPlanDetailsBody").innerHTML = renderPlanSteps(rep.after_plan);
            document.getElementById("canonicalIndexCode").textContent = rep.canonical_index_sql;
            document.getElementById("sqlPlannerExplanationText").textContent = rep.explanation;
        });
    }
});
