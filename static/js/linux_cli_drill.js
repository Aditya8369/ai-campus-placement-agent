document.addEventListener("DOMContentLoaded", () => {
    const scenarioSelect = document.getElementById("linuxScenarioSelect");
    const commandForm = document.getElementById("linuxCliCommandForm");
    const commandInput = document.getElementById("linuxCommandInput");
    const hintBtn = document.getElementById("btnToggleLinuxHint");
    const hintBanner = document.getElementById("linuxHintBanner");
    const errorBanner = document.getElementById("linuxErrorAlertBanner");
    const evalSection = document.getElementById("linuxEvalResultSection");
    const warningsBox = document.getElementById("linuxSafetyWarningsBox");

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
        document.getElementById("linuxScenarioTitle").textContent = sc.title;
        document.getElementById("linuxScenarioCategory").textContent = sc.category;
        document.getElementById("linuxScenarioDifficulty").textContent = sc.difficulty;
        document.getElementById("linuxIncidentContext").textContent = sc.incident_context;
        document.getElementById("linuxTerminalPreviewPre").textContent = sc.simulated_terminal_output;
        document.getElementById("linuxHintText").textContent = sc.hint || "";

        if (hintBanner) hintBanner.classList.add("d-none");
        if (evalSection) evalSection.classList.add("d-none");
        if (commandInput) commandInput.value = "";
        hideError();
    }

    if (scenarioSelect) {
        scenarioSelect.addEventListener("change", async () => {
            const sid = scenarioSelect.value;
            const resp = await fetch(`/api/linux-drill/scenarios?scenario_id=${encodeURIComponent(sid)}`);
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
            const scenario_id = scenarioSelect ? scenarioSelect.value : "port_8000_conflict";
            const command = commandInput ? commandInput.value : "";

            const resp = await fetch("/api/linux-drill/evaluate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ scenario_id, command }),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showError(data.message || "Could not evaluate Linux command.");
                return;
            }

            hideError();
            if (evalSection) evalSection.classList.remove("d-none");

            if (warningsBox) {
                const warns = data.safety_warnings || [];
                warningsBox.innerHTML = warns
                    .map(
                        (w) => `
            <div class="alert alert-danger mb-0" role="alert">
              <strong>${escapeHtml(w.rule)}:</strong> ${escapeHtml(w.message)}
            </div>`
                    )
                    .join("");
            }

            const card = document.getElementById("linuxVerdictCard");
            const header = document.getElementById("linuxVerdictHeader");
            if (card && header) {
                card.className = `card shadow-sm ${data.passed ? "border-success" : "border-danger"}`;
                header.textContent = data.passed
                    ? "PASS — Accurate Production Command"
                    : "FAIL — Check Flags & Safe Practice";
            }

            document.getElementById("linuxCanonicalCmdBadge").textContent = `Canonical: ${data.canonical_command}`;
            document.getElementById("linuxFeedbackMessage").textContent = data.feedback_message;
            document.getElementById("linuxSafePracticeText").textContent = data.safe_practice_explanation;

            const tbody = document.getElementById("linuxFlagBreakdownBody");
            if (tbody) {
                tbody.innerHTML = (data.flag_breakdown || [])
                    .map(
                        (fb) => `
            <tr>
              <td class="font-monospace small fw-bold text-primary">${escapeHtml(fb.flag)}</td>
              <td class="small">${escapeHtml(fb.meaning)}</td>
            </tr>`
                    )
                    .join("");
            }
        });
    }
});
