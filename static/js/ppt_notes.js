document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("pptNotesForm");
    const formHeading = document.getElementById("pptFormHeading");
    const editingIdInput = document.getElementById("editingPptNoteId");
    const cancelEditBtn = document.getElementById("btnCancelEditPpt");
    const saveBtn = document.getElementById("btnSavePptNote");
    const searchInput = document.getElementById("searchPptNotesInput");
    const listContainer = document.getElementById("pptNotesListContainer");
    const countBadge = document.getElementById("pptNotesCountBadge");
    const alertBanner = document.getElementById("pptAlertBanner");
    const exportAllBtn = document.getElementById("btnExportAllPptMarkdown");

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

    function resetFormToCreateMode() {
        if (!form) return;
        form.reset();
        if (editingIdInput) editingIdInput.value = "";
        if (formHeading) formHeading.textContent = "1. Log Company PPT Notes";
        if (saveBtn) saveBtn.textContent = "Save PPT Notes";
        if (cancelEditBtn) cancelEditBtn.classList.add("d-none");
    }

    function populateFormForEdit(note) {
        if (!note) return;
        if (editingIdInput) editingIdInput.value = note.id || "";
        document.getElementById("pptCompanyName").value = note.company_name || "";
        document.getElementById("pptTargetRole").value = note.target_role || "";
        document.getElementById("pptSessionDate").value = note.session_date || "";
        document.getElementById("pptTeamProduct").value = note.team_product_focus || "";
        document.getElementById("pptCompBond").value = note.compensation_bond_details || "";
        document.getElementById("pptTechStack").value = note.tech_stack_mentioned || "";
        document.getElementById("pptSmartQuestions").value = note.smart_questions || "";

        if (formHeading) formHeading.textContent = `Editing PPT Notes — ${note.company_name}`;
        if (saveBtn) saveBtn.textContent = "Update PPT Notes";
        if (cancelEditBtn) cancelEditBtn.classList.remove("d-none");
        form.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function renderNotesList(notes) {
        if (!listContainer) return;
        if (countBadge) countBadge.textContent = String(notes.length);

        if (!notes.length) {
            listContainer.innerHTML = `
        <p class="text-center text-muted py-4 mb-0">
          No Pre-Placement Talk notes match your search query.
        </p>`;
            return;
        }

        listContainer.innerHTML = notes
            .map((note) => {
                const qBadge = note.question_count
                    ? `• <span class="badge bg-info text-dark">${note.question_count} Interview Question(s)</span>`
                    : "";
                const serializedNote = escapeHtml(JSON.stringify(note));

                return `
          <article class="border rounded p-3" data-note-id="${escapeHtml(note.id)}">
            <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-3 pb-2 border-bottom">
              <div>
                <h3 class="h5 fw-bold mb-1">${escapeHtml(note.company_name)} — ${escapeHtml(note.target_role)}</h3>
                <div class="small text-muted">
                  Session Date: <strong>${escapeHtml(note.session_date)}</strong> ${qBadge}
                </div>
              </div>
              <div class="d-flex flex-wrap gap-2">
                <a
                  href="/api/ppt-notes/export.md?note_id=${encodeURIComponent(note.id)}"
                  class="btn btn-outline-primary btn-sm">
                  Export .md
                </a>
                <button
                  type="button"
                  class="btn btn-outline-secondary btn-sm btn-edit-ppt"
                  data-note="${serializedNote}">
                  Edit
                </button>
                <button
                  type="button"
                  class="btn btn-outline-danger btn-sm btn-delete-ppt"
                  data-id="${escapeHtml(note.id)}"
                  aria-label="Delete PPT notes for ${escapeHtml(note.company_name)}">
                  Delete
                </button>
              </div>
            </div>

            <div class="row g-3 small">
              <div class="col-md-6">
                <div class="p-2 rounded bg-body-tertiary border h-100">
                  <div class="fw-bold text-primary mb-1">Team & Product Focus</div>
                  <div style="white-space: pre-line;">${escapeHtml(note.team_product_focus || "—")}</div>
                </div>
              </div>
              <div class="col-md-6">
                <div class="p-2 rounded bg-body-tertiary border h-100">
                  <div class="fw-bold text-success mb-1">Compensation & Bond Details</div>
                  <div style="white-space: pre-line;">${escapeHtml(note.compensation_bond_details || "—")}</div>
                </div>
              </div>
              <div class="col-md-6">
                <div class="p-2 rounded bg-body-tertiary border h-100">
                  <div class="fw-bold text-info-emphasis mb-1">Tech Stack Mentioned</div>
                  <div style="white-space: pre-line;">${escapeHtml(note.tech_stack_mentioned || "—")}</div>
                </div>
              </div>
              <div class="col-md-6">
                <div class="p-2 rounded bg-body-tertiary border h-100">
                  <div class="fw-bold text-warning-emphasis mb-1">Smart Questions to Ask the Interviewer</div>
                  <div style="white-space: pre-line;">${escapeHtml(note.smart_questions || "—")}</div>
                </div>
              </div>
            </div>
          </article>`;
            })
            .join("");
    }

    async function refreshNotes() {
        const q = searchInput ? searchInput.value.trim() : "";
        if (exportAllBtn) {
            exportAllBtn.href = q
                ? `/api/ppt-notes/export.md?q=${encodeURIComponent(q)}`
                : "/api/ppt-notes/export.md";
        }
        const resp = await fetch(`/api/ppt-notes?q=${encodeURIComponent(q)}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderNotesList(data.notes);
        }
    }

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const editId = editingIdInput ? editingIdInput.value.trim() : "";
            const payload = {
                company_name: document.getElementById("pptCompanyName")?.value || "",
                target_role: document.getElementById("pptTargetRole")?.value || "",
                session_date: document.getElementById("pptSessionDate")?.value || "",
                team_product_focus: document.getElementById("pptTeamProduct")?.value || "",
                compensation_bond_details: document.getElementById("pptCompBond")?.value || "",
                tech_stack_mentioned: document.getElementById("pptTechStack")?.value || "",
                smart_questions: document.getElementById("pptSmartQuestions")?.value || "",
            };

            const endpoint = editId
                ? `/api/ppt-notes/${encodeURIComponent(editId)}`
                : "/api/ppt-notes";
            const method = editId ? "PATCH" : "POST";

            const resp = await fetch(endpoint, {
                method,
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not save PPT notes.");
                return;
            }

            resetFormToCreateMode();
            showBanner(
                "success",
                editId
                    ? `Updated PPT notes for ${data.note.company_name}.`
                    : `Saved PPT notes for ${data.note.company_name}.`
            );
            await refreshNotes();
        });
    }

    if (cancelEditBtn) {
        cancelEditBtn.addEventListener("click", resetFormToCreateMode);
    }

    if (searchInput) {
        searchInput.addEventListener("input", refreshNotes);
    }

    if (listContainer) {
        listContainer.addEventListener("click", async (e) => {
            const editBtn = e.target.closest(".btn-edit-ppt");
            if (editBtn) {
                try {
                    const parsed = JSON.parse(editBtn.dataset.note || "{}");
                    populateFormForEdit(parsed);
                } catch (err) {
                    showBanner("danger", "Could not load note for editing.");
                }
                return;
            }

            const delBtn = e.target.closest(".btn-delete-ppt");
            if (delBtn) {
                const noteId = delBtn.dataset.id;
                const resp = await fetch(`/api/ppt-notes/${encodeURIComponent(noteId)}`, {
                    method: "DELETE",
                    headers: {
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                });
                if (resp.ok) {
                    showBanner("info", "PPT note deleted.");
                    await refreshNotes();
                }
            }
        });
    }
});
