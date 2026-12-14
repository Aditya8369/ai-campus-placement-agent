document.addEventListener("DOMContentLoaded", () => {
    const prefillSelect = document.getElementById("prefillAnalysisSelect");
    const exportBtn = document.getElementById("btnExportResumeDocx");
    const alertBanner = document.getElementById("builderAlertBanner");

    const SECTION_KEYS = [
        "summary",
        "education",
        "skills",
        "experience",
        "projects",
        "certifications",
    ];

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function escapeHtml(value) {
        const div = document.createElement("div");
        div.textContent = value == null ? "" : String(value);
        return div.innerHTML;
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function formatSectionHtml(rawText) {
        const lines = (rawText || "")
            .split(/\r?\n/)
            .map((l) => l.trim())
            .filter(Boolean);

        if (!lines.length) return "";

        let html = "";
        let inList = false;

        for (const line of lines) {
            const isBullet = /^[-•*]\s+/.test(line);
            if (isBullet) {
                if (!inList) {
                    html += '<ul class="mb-1 ps-3">';
                    inList = true;
                }
                html += `<li>${escapeHtml(line.replace(/^[-•*]\s+/, ""))}</li>`;
            } else {
                if (inList) {
                    html += "</ul>";
                    inList = false;
                }
                html += `<p class="mb-1">${escapeHtml(line)}</p>`;
            }
        }
        if (inList) html += "</ul>";
        return html;
    }

    function collectFormPayload() {
        return {
            contact: {
                full_name: (document.getElementById("rbFullName")?.value || "").trim(),
                email: (document.getElementById("rbEmail")?.value || "").trim(),
                phone: (document.getElementById("rbPhone")?.value || "").trim(),
                location: (document.getElementById("rbLocation")?.value || "").trim(),
                linkedin: (document.getElementById("rbLinkedin")?.value || "").trim(),
                github: (document.getElementById("rbGithub")?.value || "").trim(),
            },
            summary: document.getElementById("rbSummary")?.value || "",
            education: document.getElementById("rbEducation")?.value || "",
            skills: document.getElementById("rbSkills")?.value || "",
            experience: document.getElementById("rbExperience")?.value || "",
            projects: document.getElementById("rbProjects")?.value || "",
            certifications: document.getElementById("rbCertifications")?.value || "",
        };
    }

    function renderLivePreview() {
        const data = collectFormPayload();
        const nameEl = document.getElementById("previewFullName");
        const contactEl = document.getElementById("previewContactLine");

        if (nameEl) {
            nameEl.textContent = data.contact.full_name || "Your Full Name";
        }
        if (contactEl) {
            const items = [
                data.contact.email,
                data.contact.phone,
                data.contact.location,
                data.contact.linkedin,
                data.contact.github,
            ].filter(Boolean);
            contactEl.textContent = items.join(" | ");
        }

        SECTION_KEYS.forEach((key) => {
            const block = document.getElementById(`previewBlock-${key}`);
            const target = document.getElementById(`previewText-${key}`);
            const content = (data[key] || "").trim();
            if (!block || !target) return;

            if (content) {
                block.classList.remove("d-none");
                target.innerHTML = formatSectionHtml(content);
            } else {
                block.classList.add("d-none");
                target.innerHTML = "";
            }
        });
    }

    document.querySelectorAll(".rb-input").forEach((el) => {
        el.addEventListener("input", renderLivePreview);
    });

    if (prefillSelect) {
        prefillSelect.addEventListener("change", () => {
            const selectedId = prefillSelect.value;
            if (selectedId) {
                window.location.href = `/resume-builder?analysis_id=${encodeURIComponent(selectedId)}`;
            }
        });
    }

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const payload = collectFormPayload();
            exportBtn.disabled = true;
            const origLabel = exportBtn.textContent;
            exportBtn.textContent = "Generating DOCX...";

            try {
                const resp = await fetch("/api/resume-builder/export-docx", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify(payload),
                });

                if (!resp.ok) {
                    const errData = await resp.json().catch(() => ({}));
                    showBanner("danger", errData.message || "Could not export DOCX resume.");
                    return;
                }

                const blob = await resp.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                const safeName = (payload.contact.full_name || "Resume").replace(/[^A-Za-z0-9_-]+/g, "_");
                a.href = url;
                a.download = `${safeName}_ATS_Resume.docx`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);

                showBanner("success", "Single-column ATS resume exported as DOCX.");
            } catch (err) {
                showBanner("danger", "Network error while generating DOCX file.");
            } finally {
                exportBtn.disabled = false;
                exportBtn.textContent = origLabel;
            }
        });
    }

    // Initial render on page load (populates live preview from prefilled fields immediately)
    renderLivePreview();
});
