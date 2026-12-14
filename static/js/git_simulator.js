document.addEventListener("DOMContentLoaded", () => {
    const scenarioSelect = document.getElementById("gitScenarioSelect");
    const commandForm = document.getElementById("gitTerminalCommandForm");
    const commandInput = document.getElementById("gitCommandInput");
    const hintBtn = document.getElementById("btnToggleGitHint");
    const hintBanner = document.getElementById("gitHintBanner");
    const errorBanner = document.getElementById("gitErrorAlertBanner");
    const evalSection = document.getElementById("gitEvaluationResultSection");
    const warningsContainer = document.getElementById("gitDestructiveWarningsContainer");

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
        if (!errorBanner) return;
        errorBanner.textContent = msg;
        errorBanner.classList.remove("d-none");
    }

    function hideError() {
        if (errorBanner) errorBanner.classList.add("d-none");
    }

    function renderScenario(sc) {
        if (!sc) return;
        document.getElementById("gitScenarioTitle").textContent = sc.title;
        document.getElementById("gitScenarioCategory").textContent = sc.category;
        document.getElementById("gitScenarioDifficulty").textContent = sc.difficulty;
        document.getElementById("gitScenarioPrompt").textContent = sc.prompt;
        document.getElementById("gitCurrentBranchLabel").textContent = sc.repo_state.current_branch;
        document.getElementById("gitWorkingTreeLabel").textContent = `Working Tree: ${sc.repo_state.working_tree}`;
        document.getElementById("gitInitialGraphPre").textContent = (sc.repo_state.initial_graph || []).join("\n");
        document.getElementById("gitTargetGraphPre").textContent = (sc.repo_state.target_graph || []).join("\n");
        document.getElementById("gitHintText").textContent = sc.hint || "";

        if (hintBanner) hintBanner.classList.add("d-none");
        if (evalSection) evalSection.classList.add("d-none");
        if (commandInput) commandInput.value = "";
        hideError();
    }

    if (scenarioSelect) {
        scenarioSelect.addEventListener("change", async () => {
            const sid = scenarioSelect.value;
            const resp = await fetch(`/api/git-simulator/scenarios?scenario_id=${encodeURIComponent(sid)}`);
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderScenario(data.scenario);
            }
        });
    }

    if (hintBtn && hintBanner) {
        hintBtn.addEventListener("click", () => {
            hintBanner.classList.toggle("d-none");
        });
    }

    if (commandForm) {
        commandForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const scenario_id = scenarioSelect ? scenarioSelect.value : "soft_reset_last_commit";
            const command = commandInput ? commandInput.value : "";

            const resp = await fetch("/api/git-simulator/evaluate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ scenario_id, command }),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showError(data.message || "Could not evaluate Git command.");
                return;
            }

            hideError();
            if (evalSection) evalSection.classList.remove("d-none");

            if (warningsContainer) {
                const warns = data.destructive_warnings || [];
                warningsContainer.innerHTML = warns
                    .map(
                        (w) => `
            <div class="alert alert-${w.severity === "danger" ? "danger" : "warning"} mb-0" role="alert">
              <strong>Safety Warning (${escapeHtml(w.flag)}):</strong> ${escapeHtml(w.message)}
            </div>`
                    )
                    .join("");
            }

            const verdictCard = document.getElementById("gitVerdictCard");
            const verdictHeader = document.getElementById("gitVerdictHeader");
            if (verdictCard && verdictHeader) {
                verdictCard.className = `card shadow-sm ${data.passed ? "border-success" : "border-danger"
                    }`;
                verdictHeader.textContent = data.passed
                    ? "PASS — Safe Repository Transition"
                    : "FAIL — Check Command & Branch Mechanics";
            }

            document.getElementById("gitCanonicalCmdBadge").textContent = `Recommended: ${data.canonical_command}`;
            document.getElementById("gitFeedbackMessageText").textContent = data.feedback_message;
            document.getElementById("gitBranchGraphExplanationText").textContent = data.branch_graph_explanation;
        });
    }
});
