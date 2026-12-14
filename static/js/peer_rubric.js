document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("peerRubricForm");
    const alertBanner = document.getElementById("rubricAlertBanner");
    const liveScoreBadge = document.getElementById("liveScoreBadge");
    const markdownPreview = document.getElementById("shareableMarkdownPreview");
    const copyMdBtn = document.getElementById("btnCopyShareableMarkdown");
    const savedList = document.getElementById("savedScorecardsList");
    const savedCountBadge = document.getElementById("savedSessionsCount");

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

    function collectFormState() {
        const ratings = {};
        const dimensions = [];
        document.querySelectorAll(".rubric-rating-select").forEach((sel) => {
            const id = sel.dataset.dimensionId;
            const label = sel.dataset.dimensionLabel || id;
            const val = parseInt(sel.value || "4", 10);
            ratings[id] = val;
            dimensions.push({ id, label, rating: val });
        });

        return {
            interviewee_name: document.getElementById("rubricInterviewee")?.value.trim() || "",
            interviewer_name: document.getElementById("rubricInterviewer")?.value.trim() || "Peer Partner",
            problem_title: document.getElementById("rubricProblem")?.value.trim() || "",
            round_type: document.getElementById("rubricRoundType")?.value || "DSA & Problem Solving",
            session_date: document.getElementById("rubricDate")?.value || "",
            ratings,
            dimensions,
            strengths: document.getElementById("rubricStrengths")?.value.trim() || "",
            action_items: document.getElementById("rubricActionItems")?.value.trim() || "",
        };
    }

    function classifyBand(pct) {
        if (pct >= 85) return "Strong Hire Signal — Interview Ready";
        if (pct >= 70) return "Hire / Solid Performance — Polish Minor Gaps";
        if (pct >= 55) return "Borderline — Practice Timed Dry Runs & Complexity";
        return "Needs Foundational Practice — Focus on Action Items";
    }

    function updateLivePreview() {
        const state = collectFormState();
        const total = state.dimensions.reduce((acc, d) => acc + d.rating, 0);
        const maxScore = state.dimensions.length * 5;
        const avg = (total / Math.max(1, state.dimensions.length)).toFixed(2);
        const pct = ((total / Math.max(1, maxScore)) * 100).toFixed(1);

        if (liveScoreBadge) {
            liveScoreBadge.textContent = `${total} / ${maxScore} (${pct}%)`;
        }

        const lines = [
            `# Peer Mock Interview Scorecard — ${state.interviewee_name || "Candidate"}`,
            "",
            `- **Problem / Topic:** ${state.problem_title || "Mock Interview Session"} (${state.round_type})`,
            `- **Peer Interviewer:** ${state.interviewer_name || "Peer Partner"}`,
            `- **Date:** ${state.session_date || "Today"}`,
            `- **Overall Score:** **${total} / ${maxScore}** (${pct}% | Avg: ${avg}/5.0)`,
            `- **Readiness Verdict:** ${classifyBand(parseFloat(pct))}`,
            "",
            "## Dimension Breakdown (1–5 Scale)",
            "",
            "| Engineering Dimension | Score | Rating Bar |",
            "| :--- | :---: | :--- |",
        ];

        state.dimensions.forEach((d) => {
            const stars = "★".repeat(d.rating) + "☆".repeat(5 - d.rating);
            lines.push(`| ${d.label} | **${d.rating} / 5** | \`${stars}\` |`);
        });

        lines.push("", "## Key Strengths", "");
        const strengthLines = state.strengths
            .split(/\r?\n/)
            .map((l) => l.replace(/^[-•*]\s+/, "").trim())
            .filter(Boolean);
        if (strengthLines.length) {
            strengthLines.forEach((s) => lines.push(`- ${s}`));
        } else {
            lines.push("- Clear engagement throughout the mock interview session.");
        }

        lines.push("", "## Actionable Next Steps", "");
        const actionLines = state.action_items
            .split(/\r?\n/)
            .map((l) => l.replace(/^[-•*]\s+/, "").trim())
            .filter(Boolean);
        if (actionLines.length) {
            actionLines.forEach((a) => lines.push(`- [ ] ${a}`));
        } else {
            lines.push("- [ ] Attempt a harder follow-up variant under a strict 35-minute timer.");
        }

        if (markdownPreview) {
            markdownPreview.value = lines.join("\n");
        }
    }

    async function refreshSavedSessions() {
        const resp = await fetch("/api/peer-rubric/sessions");
        const data = await resp.json();
        if (!resp.ok || !data.success || !savedList) return;

        if (savedCountBadge) savedCountBadge.textContent = String(data.count);
        const items = data.sessions || [];
        if (!items.length) {
            savedList.innerHTML = '<p class="small text-muted mb-0">No saved scorecards yet.</p>';
            return;
        }

        savedList.innerHTML = items
            .map(
                (s) => `
        <div class="border rounded p-2 d-flex justify-content-between align-items-center gap-2" data-session-id="${escapeHtml(s.id)}">
          <div class="small">
            <div class="fw-bold">${escapeHtml(s.interviewee_name)} — ${s.total_score}/${s.max_score} (${s.percentage_score}%)</div>
            <div class="text-muted">${escapeHtml(s.problem_title)} • ${escapeHtml(s.session_date)}</div>
          </div>
          <div class="d-flex gap-1">
            <a href="/api/peer-rubric/sessions/${encodeURIComponent(s.id)}/export.md" class="btn btn-outline-primary btn-sm py-0 px-2">.md</a>
            <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2 btn-delete-scorecard" data-id="${escapeHtml(s.id)}">×</button>
          </div>
        </div>`
            )
            .join("");
    }

    document.querySelectorAll(".rubric-rating-select, .rubric-meta-input").forEach((el) => {
        el.addEventListener("input", updateLivePreview);
        el.addEventListener("change", updateLivePreview);
    });

    if (copyMdBtn && markdownPreview) {
        copyMdBtn.addEventListener("click", async () => {
            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(markdownPreview.value);
                } else {
                    markdownPreview.select();
                    document.execCommand("copy");
                }
                const orig = copyMdBtn.textContent;
                copyMdBtn.textContent = "Copied!";
                setTimeout(() => {
                    copyMdBtn.textContent = orig;
                }, 1600);
            } catch (err) {
                showBanner("danger", "Could not copy Markdown to clipboard.");
            }
        });
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const state = collectFormState();
            const resp = await fetch("/api/peer-rubric/sessions", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(state),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not save scorecard session.");
                return;
            }

            if (markdownPreview && data.session.markdown_summary) {
                markdownPreview.value = data.session.markdown_summary;
            }
            showBanner("success", `Saved mock scorecard for ${data.session.interviewee_name}.`);
            await refreshSavedSessions();
        });
    }

    if (savedList) {
        savedList.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-scorecard");
            if (!delBtn) return;
            const sid = delBtn.dataset.id;
            const resp = await fetch(`/api/peer-rubric/sessions/${encodeURIComponent(sid)}`, {
                method: "DELETE",
                headers: {
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
            });
            if (resp.ok) {
                showBanner("info", "Scorecard session deleted.");
                await refreshSavedSessions();
            }
        });
    }

    updateLivePreview();
});
