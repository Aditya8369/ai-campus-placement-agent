document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("projectPitchForm");
    const alertBanner = document.getElementById("pitchAlertBanner");
    const emptyState = document.getElementById("pitchOutputEmptyState");
    const outputSection = document.getElementById("pitchOutputSection");
    const cardsContainer = document.getElementById("fourPartPitchCardsContainer");
    const followupsList = document.getElementById("pitchFollowupQuestionsList");
    const copyBtn = document.getElementById("btnCopyPitchClipboard");
    const exportMdBtn = document.getElementById("btnDownloadPitchMarkdown");

    let latestPitch = null;
    let latestPayload = null;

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

    function collectFormPayload() {
        return {
            project_name: document.getElementById("pitchProjectName")?.value || "",
            repo_url: document.getElementById("pitchRepoUrl")?.value || "",
            role_context: document.getElementById("pitchRoleContext")?.value || "",
            tech_stack: document.getElementById("pitchTechStack")?.value || "",
            problem_statement: document.getElementById("pitchProblem")?.value || "",
            architecture_notes: document.getElementById("pitchArchitecture")?.value || "",
            bug_tradeoff: document.getElementById("pitchBugTradeoff")?.value || "",
            impact_metrics: document.getElementById("pitchImpact")?.value || "",
        };
    }

    function renderGeneratedPitch(pitch) {
        if (!pitch || !outputSection || !cardsContainer) return;

        if (emptyState) emptyState.classList.add("d-none");
        outputSection.classList.remove("d-none");

        document.getElementById("pitchOutputTitle").textContent = `${pitch.project_name} — 4-Part Pitch`;
        document.getElementById(
            "pitchDurationTelemetry"
        ).textContent = `~${pitch.estimated_speaking_seconds}s spoken delivery (${pitch.word_count} words)`;

        cardsContainer.innerHTML = (pitch.parts || [])
            .map(
                (part) => `
        <div class="border rounded p-3 bg-body-tertiary">
          <div class="small fw-bold text-primary text-uppercase mb-1">${escapeHtml(part.title)}</div>
          <p class="small mb-0">${escapeHtml(part.script)}</p>
        </div>`
            )
            .join("");

        if (followupsList) {
            followupsList.innerHTML = (pitch.followup_questions || [])
                .map((q) => `<li>${escapeHtml(q)}</li>`)
                .join("");
        }
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const payload = collectFormPayload();

            const resp = await fetch("/api/project-pitch/generate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not generate project pitch.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            latestPayload = payload;
            latestPitch = data.pitch;
            renderGeneratedPitch(data.pitch);
        });
    }

    if (copyBtn) {
        copyBtn.addEventListener("click", async () => {
            if (!latestPitch) return;
            const textToCopy = latestPitch.markdown_export || latestPitch.full_spoken_script;
            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(textToCopy);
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
    }

    if (exportMdBtn) {
        exportMdBtn.addEventListener("click", async () => {
            if (!latestPayload) return;
            const resp = await fetch("/api/project-pitch/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(latestPayload),
            });

            if (!resp.ok) {
                showBanner("danger", "Could not export pitch Markdown.");
                return;
            }

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            const slug = (latestPayload.project_name || "Project").replace(/[^A-Za-z0-9_-]+/g, "_");
            a.href = url;
            a.download = `${slug}_Interview_Pitch.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
