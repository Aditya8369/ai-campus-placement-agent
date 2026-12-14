document.addEventListener("DOMContentLoaded", () => {
    const challengeSelect = document.getElementById("sqlChallengeSelect");
    const editorTextarea = document.getElementById("sqlQueryEditorTextarea");
    const runBtn = document.getElementById("btnRunSqlQuery");
    const hintBtn = document.getElementById("btnToggleSqlHint");
    const hintBox = document.getElementById("sqlHintBox");
    const errorBanner = document.getElementById("sqlErrorAlertBanner");
    const resultsSection = document.getElementById("sqlExecutionResultsSection");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function escapeHtml(val) {
        const div = document.createElement("div");
        div.textContent = val == null ? "NULL" : String(val);
        return div.innerHTML;
    }

    function showError(msg) {
        if (!errorBanner) return;
        errorBanner.textContent = msg;
        errorBanner.classList.remove("d-none");
    }

    function hideError() {
        if (errorBanner) errorBanner.classList.add("d-none");
    }

    function renderResultTable(containerEl, resultBlock) {
        if (!containerEl) return;
        const cols = (resultBlock && resultBlock.columns) || [];
        const rows = (resultBlock && resultBlock.rows) || [];

        if (!cols.length) {
            containerEl.innerHTML = '<p class="p-3 small text-muted mb-0">No columns returned.</p>';
            return;
        }

        const headHtml = cols.map((c) => `<th>${escapeHtml(c)}</th>`).join("");
        const bodyHtml = rows.length
            ? rows
                .map(
                    (r) =>
                        `<tr>${r
                            .map((cell) => `<td>${cell === null ? '<em class="text-muted">NULL</em>' : escapeHtml(cell)}</td>`)
                            .join("")}</tr>`
                )
                .join("")
            : `<tr><td colspan="${cols.length}" class="text-center text-muted">0 rows returned</td></tr>`;

        containerEl.innerHTML = `
      <table class="table table-sm table-bordered font-monospace small mb-0">
        <thead class="table-light"><tr>${headHtml}</tr></thead>
        <tbody>${bodyHtml}</tbody>
      </table>`;
    }

    function renderChallengeDetails(ch) {
        if (!ch) return;
        document.getElementById("sqlChallengeTitle").textContent = ch.title;
        document.getElementById("sqlChallengeDifficulty").textContent = ch.difficulty;
        document.getElementById("sqlProblemStatement").textContent = ch.problem_statement;
        document.getElementById("sqlHintText").textContent = ch.hint || "";
        if (hintBox) hintBox.classList.add("d-none");
        if (resultsSection) resultsSection.classList.add("d-none");
        hideError();

        const tagsBox = document.getElementById("sqlCompanyTagsBox");
        if (tagsBox) {
            tagsBox.innerHTML = (ch.company_tags || [])
                .map((t) => `<span class="badge bg-info text-dark">${escapeHtml(t)}</span>`)
                .join(" ");
        }

        const schemaBox = document.getElementById("sqlSchemaPreviewContainer");
        if (schemaBox) {
            schemaBox.innerHTML = (ch.tables || [])
                .map((tbl) => {
                    const colNames = (tbl.columns || []).map((c) => c.name).join(", ");
                    const ths = (tbl.columns || [])
                        .map(
                            (c) =>
                                `<th>${escapeHtml(c.name)} <span class="text-muted fw-normal">(${escapeHtml(
                                    c.type
                                )})</span></th>`
                        )
                        .join("");
                    const trs = (tbl.sample_rows || [])
                        .map((r) => `<tr>${r.map((cell) => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`)
                        .join("");

                    return `
            <div class="col-md-6">
              <div class="border rounded p-2 bg-body-tertiary h-100">
                <div class="small fw-bold font-monospace text-primary mb-1">
                  TABLE ${escapeHtml(tbl.name)} (${escapeHtml(colNames)})
                </div>
                <div class="table-responsive">
                  <table class="table table-sm table-bordered font-monospace small mb-0">
                    <thead class="table-light"><tr>${ths}</tr></thead>
                    <tbody>${trs}</tbody>
                  </table>
                </div>
              </div>
            </div>`;
                })
                .join("");
        }

        if (editorTextarea) {
            editorTextarea.value = ch.starter_query || "";
        }
    }

    if (challengeSelect) {
        challengeSelect.addEventListener("change", async () => {
            const cid = challengeSelect.value;
            const resp = await fetch(`/api/sql-sandbox/challenges?challenge_id=${encodeURIComponent(cid)}`);
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderChallengeDetails(data.challenge);
            }
        });
    }

    if (hintBtn && hintBox) {
        hintBtn.addEventListener("click", () => {
            hintBox.classList.toggle("d-none");
        });
    }

    if (runBtn) {
        runBtn.addEventListener("click", async () => {
            const challenge_id = challengeSelect ? challengeSelect.value : "second_highest_salary";
            const sql = editorTextarea ? editorTextarea.value : "";

            runBtn.disabled = true;
            const origLabel = runBtn.textContent;
            runBtn.textContent = "Running...";

            try {
                const resp = await fetch("/api/sql-sandbox/run", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify({ challenge_id, sql }),
                });
                const data = await resp.json();

                if (!resp.ok || !data.success) {
                    if (resultsSection) resultsSection.classList.add("d-none");
                    showError(data.message || "SQL execution failed.");
                    return;
                }

                hideError();
                if (resultsSection) resultsSection.classList.remove("d-none");

                const assertionBanner = document.getElementById("sqlAssertionBanner");
                const assertionMsg = document.getElementById("sqlAssertionMessage");
                const timeBadge = document.getElementById("sqlExecutionTimeBadge");

                if (assertionBanner) {
                    assertionBanner.className = `alert ${data.passed ? "alert-success" : "alert-danger"
                        } mb-3 d-flex justify-content-between align-items-center`;
                }
                if (assertionMsg) {
                    assertionMsg.textContent = `${data.passed ? "PASS:" : "FAIL:"} ${data.assertion_message}`;
                }
                if (timeBadge) {
                    timeBadge.textContent = `${data.execution_time_ms} ms`;
                }

                renderResultTable(document.getElementById("actualSqlResultContainer"), data.actual);
                renderResultTable(document.getElementById("expectedSqlResultContainer"), data.expected);
            } catch (err) {
                showError("Network error while running SQL query.");
            } finally {
                runBtn.disabled = false;
                runBtn.textContent = origLabel;
            }
        });
    }
});
