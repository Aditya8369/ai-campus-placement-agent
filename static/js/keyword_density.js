document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("keywordDensityForm");
    const textarea = document.getElementById("densityResumeTextarea");
    const alertBanner = document.getElementById("densityAlertBanner");
    const reportSection = document.getElementById("densityReportSection");
    const exportBtn = document.getElementById("btnExportDensityMd");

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

    function renderAuditReport(audit) {
        if (!audit || !reportSection) return;
        reportSection.classList.remove("d-none");

        const s = audit.summary;
        document.getElementById("statDensityScore").textContent = `${s.balance_score} / 100`;
        document.getElementById("statDensityWords").textContent = `${s.total_words} / ${s.unique_content_words}`;
        document.getElementById("statOverRepeatedCount").textContent = String(s.over_repeated_count);
        document.getElementById("statMissingSectionsCount").textContent = String(s.missing_sections_count);

        const detectedBox = document.getElementById("detectedSectionsBadges");
        if (detectedBox) {
            detectedBox.innerHTML = (audit.detected_sections || []).length
                ? audit.detected_sections
                    .map(
                        (sec) =>
                            `<span class="badge bg-success">${escapeHtml(sec.label)} (${sec.position_pct}% down)</span>`
                    )
                    .join(" ")
                : '<span class="small text-muted">No standard section headers detected.</span>';
        }

        const missingBox = document.getElementById("missingSectionsBadges");
        if (missingBox) {
            missingBox.innerHTML = (audit.missing_sections || []).length
                ? audit.missing_sections
                    .map((sec) => `<span class="badge bg-danger">Missing: ${escapeHtml(sec.label)}</span>`)
                    .join(" ")
                : '<span class="badge bg-light text-success border">All 5 standard sections present!</span>';
        }

        const skillsTbody = document.getElementById("topTechSkillsTableBody");
        if (skillsTbody) {
            const skills = audit.top_technical_skills || [];
            skillsTbody.innerHTML = skills.length
                ? skills
                    .map(
                        (sk) => `
              <tr class="${sk.is_buried ? "table-warning" : ""}">
                <td class="fw-bold small">${escapeHtml(sk.skill)}</td>
                <td class="font-monospace small">${sk.count}x (${sk.density_pct}%)</td>
                <td class="font-monospace small">${sk.first_appearance_pct}%</td>
                <td>
                  <span class="badge ${sk.is_buried ? "bg-warning text-dark" : "bg-success"}">
                    ${escapeHtml(sk.placement_status)}
                  </span>
                </td>
              </tr>`
                    )
                    .join("")
                : '<tr><td colspan="4" class="text-center text-muted small py-3">No canonical technical skills detected.</td></tr>';
        }

        const repeatBox = document.getElementById("overRepeatedWordsContainer");
        if (repeatBox) {
            const repeats = audit.over_repeated_words || [];
            repeatBox.innerHTML = repeats.length
                ? repeats
                    .map(
                        (rw) => `
              <div class="border rounded p-2 bg-body-tertiary small">
                <div class="d-flex justify-content-between align-items-center mb-1">
                  <strong class="font-monospace text-danger">${escapeHtml(rw.word)}</strong>
                  <span class="badge bg-warning text-dark">${rw.count}x (${rw.density_pct}%)</span>
                </div>
                <div class="text-muted">${escapeHtml(rw.recommendation)}</div>
              </div>`
                    )
                    .join("")
                : '<p class="small text-success mb-0">No over-repeated words or buzzword stuffing detected!</p>';
        }
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const resume_text = textarea ? textarea.value : "";

            const resp = await fetch("/api/keyword-density/analyze", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ resume_text }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not analyze resume keyword density.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            renderAuditReport(data.audit);
        });
    }

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const resume_text = textarea ? textarea.value : "";
            const resp = await fetch("/api/keyword-density/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ resume_text }),
            });
            if (!resp.ok) {
                const err = await resp.json().catch(() => ({}));
                showBanner("danger", err.message || "Paste resume text before exporting.");
                return;
            }

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "resume_keyword_density_audit.md";
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
