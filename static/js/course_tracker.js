(function () {
  "use strict";

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute("content")) return meta.getAttribute("content");
    const root = document.getElementById("courseTrackerRoot") || document.getElementById("roadmapCourseTrackerCard");
    return root ? (root.getAttribute("data-csrf-token") || "") : "";
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeHref(url) {
    const raw = String(url || "").trim();
    return /^https?:\/\//i.test(raw) ? raw : "";
  }

  async function apiRequest(url, options) {
    const opts = Object.assign({}, options || {});
    const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    const csrf = getCsrfToken();
    if (csrf && opts.method && opts.method !== "GET") {
      headers["X-CSRFToken"] = csrf;
    }
    opts.headers = headers;
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  function copyText(text, btn) {
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(() => {
        if (btn) {
          const orig = btn.innerHTML;
          btn.innerHTML = '<i class="fa-solid fa-check me-1"></i>Copied!';
          setTimeout(() => { btn.innerHTML = orig; }, 1600);
        }
      }).catch(() => {});
    }
  }

  // Delegate copy resume line anywhere on page (works on both /courses and dashboard roadmap)
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".btn-copy-resume-line");
    if (!btn) return;
    copyText(btn.getAttribute("data-resume-line") || "", btn);
  });

  // Standalone /courses page wiring
  const root = document.getElementById("courseTrackerRoot");
  if (root) {
    const form = document.getElementById("courseTrackerForm");
    const editIdInput = document.getElementById("editingCourseId");
    const titleInput = document.getElementById("courseTitleInput");
    const platformInput = document.getElementById("coursePlatformInput");
    const skillInput = document.getElementById("courseSkillInput");
    const urlInput = document.getElementById("courseUrlInput");
    const progressRange = document.getElementById("courseProgressRange");
    const progressNum = document.getElementById("courseProgressInput");
    const progressLabel = document.getElementById("courseProgressLabel");
    const notesInput = document.getElementById("courseNotesInput");
    const alertBox = document.getElementById("courseFormAlert");
    const saveBtnLabel = document.getElementById("btnSaveCourseLabel");
    const cancelEditBtn = document.getElementById("btnCancelCourseEdit");

    let currentCourses = [];
    let activeStatusFilter = "";

    function showAlert(msg, isError) {
      if (!alertBox) return;
      alertBox.textContent = msg;
      alertBox.className = `small ${isError ? "text-danger" : "text-success fw-semibold"}`;
      alertBox.classList.remove("d-none");
    }

    function syncProgress(val) {
      const clamped = Math.max(0, Math.min(100, parseInt(val || 0, 10) || 0));
      if (progressRange) progressRange.value = String(clamped);
      if (progressNum) progressNum.value = String(clamped);
      if (progressLabel) progressLabel.textContent = `${clamped}%`;
    }

    if (progressRange) {
      progressRange.addEventListener("input", () => syncProgress(progressRange.value));
    }
    if (progressNum) {
      progressNum.addEventListener("input", () => syncProgress(progressNum.value));
    }

    function resetForm() {
      if (editIdInput) editIdInput.value = "";
      if (form) form.reset();
      syncProgress(0);
      if (saveBtnLabel) saveBtnLabel.textContent = "Add Course";
      if (cancelEditBtn) cancelEditBtn.classList.add("d-none");
    }

    if (cancelEditBtn) {
      cancelEditBtn.addEventListener("click", resetForm);
    }

    function renderSummary(data) {
      currentCourses = Array.isArray(data.courses) ? data.courses : currentCourses;
      const stats = data.stats || {};
      const setTxt = (id, val) => {
        const el = document.getElementById(id);
        if (el && val !== undefined) el.textContent = String(val);
      };
      setTxt("statTotalCourses", stats.total ?? 0);
      setTxt("statCompletedCourses", stats.completed ?? 0);
      setTxt("statInProgressCourses", stats.in_progress ?? 0);
      setTxt("statLinkedSkillsCompleted", stats.linked_skills_completed ?? 0);

      const completedBox = document.getElementById("completedCoursesContainer");
      const completed = Array.isArray(data.completed_courses) ? data.completed_courses : [];
      if (completedBox) {
        if (!completed.length) {
          completedBox.innerHTML = '<p class="text-muted small mb-0">Reach 100% progress on a course to unlock an ATS-ready resume bullet line and mark its linked roadmap skill as completed.</p>';
        } else {
          completedBox.innerHTML = '<div class="row g-3">' + completed.map((c) => {
            const href = safeHref(c.course_url);
            return `
              <div class="col-md-6">
                <div class="p-3 rounded-3 border bg-success-subtle border-success-subtle h-100">
                  <div class="d-flex justify-content-between align-items-start gap-2 mb-1">
                    <strong class="text-dark">${escapeHtml(c.course_title)}</strong>
                    ${c.target_skill ? `<span class="badge bg-success text-white rounded-pill">${escapeHtml(c.target_skill)} &bull; Completed</span>` : ""}
                  </div>
                  <div class="small text-secondary mb-2">
                    ${c.platform ? `<span>${escapeHtml(c.platform)}</span>` : ""}
                    ${href ? ` &bull; <a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">Course Link</a>` : ""}
                  </div>
                  ${c.suggested_resume_line ? `
                    <div class="bg-white p-2 rounded border">
                      <div class="small fw-semibold text-primary mb-1">Suggested Resume Line:</div>
                      <div class="d-flex align-items-start justify-content-between gap-2">
                        <span class="small text-dark">${escapeHtml(c.suggested_resume_line)}</span>
                        <button type="button" class="btn btn-sm btn-outline-primary text-nowrap btn-copy-resume-line" data-resume-line="${escapeHtml(c.suggested_resume_line)}">
                          <i class="fa-regular fa-copy me-1"></i>Copy
                        </button>
                      </div>
                    </div>` : ""}
                </div>
              </div>
            `;
          }).join("") + "</div>";
        }
      }

      const skillsBox = document.getElementById("linkedSkillsContainer");
      const linkedSkills = Array.isArray(data.linked_skills) ? data.linked_skills : [];
      if (skillsBox) {
        if (!linkedSkills.length) {
          skillsBox.innerHTML = '<p class="text-muted small mb-0">No target skills linked yet. Add a target skill when adding a course to automatically update your roadmap skill badges.</p>';
        } else {
          skillsBox.innerHTML = '<div class="d-flex flex-wrap gap-2">' + linkedSkills.map((sk) => {
            const cls = sk.status === "completed" ? "bg-success-subtle border-success" : (sk.status === "in_progress" ? "bg-warning-subtle border-warning" : "bg-light");
            const badgeCls = sk.status === "completed" ? "bg-success" : (sk.status === "in_progress" ? "bg-warning text-dark" : "bg-secondary");
            const label = sk.status === "completed" ? "Completed" : (sk.status === "in_progress" ? `In Progress (${sk.max_progress_pct}%)` : "Not Started");
            return `
              <div class="p-2 px-3 rounded-3 border ${cls}">
                <span class="fw-semibold text-dark">${escapeHtml(sk.skill)}</span>
                <span class="badge ms-1 rounded-pill ${badgeCls}">${label}</span>
              </div>
            `;
          }).join("") + "</div>";
        }
      }

      const listBox = document.getElementById("trackedCoursesList");
      if (listBox) {
        const visible = activeStatusFilter ? currentCourses.filter((c) => c.status === activeStatusFilter) : currentCourses;
        if (!visible.length) {
          listBox.innerHTML = '<p class="text-muted small mb-0">No courses match this filter yet.</p>';
        } else {
          listBox.innerHTML = '<div class="d-flex flex-column gap-3">' + visible.map((c) => {
            const href = safeHref(c.course_url);
            const badgeCls = c.status === "completed" ? "bg-success" : (c.status === "in_progress" ? "bg-primary" : "bg-secondary");
            const barCls = c.status === "completed" ? "bg-success" : "bg-primary";
            const statusTitle = String(c.status || "not_started").replace(/_/g, " ");
            return `
              <div class="p-3 rounded-3 border bg-light-subtle course-item-card" data-course-id="${escapeHtml(c.id)}">
                <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
                  <div>
                    <h3 class="h6 fw-bold mb-1 text-dark">
                      ${escapeHtml(c.course_title)}
                      ${c.platform ? `<span class="badge bg-light text-secondary border ms-1">${escapeHtml(c.platform)}</span>` : ""}
                      ${c.target_skill ? `<span class="badge bg-primary-subtle text-primary border rounded-pill ms-1">${escapeHtml(c.target_skill)}</span>` : ""}
                    </h3>
                    ${href ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer" class="small text-decoration-none"><i class="fa-solid fa-arrow-up-right-from-square me-1"></i>${escapeHtml(href)}</a>` : ""}
                  </div>
                  <div class="d-flex align-items-center gap-2">
                    <span class="badge rounded-pill ${badgeCls}">${c.progress_pct}% &bull; ${escapeHtml(statusTitle)}</span>
                    <button type="button" class="btn btn-sm btn-outline-primary btn-edit-course" data-course-id="${escapeHtml(c.id)}">Edit</button>
                    <button type="button" class="btn btn-sm btn-outline-danger btn-delete-course" data-course-id="${escapeHtml(c.id)}">Delete</button>
                  </div>
                </div>
                <div class="progress rounded-pill mb-2" style="height: 8px;">
                  <div class="progress-bar ${barCls}" style="width: ${c.progress_pct}%;"></div>
                </div>
                <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 small">
                  <div class="d-flex align-items-center gap-2">
                    <label class="text-secondary mb-0">Quick progress:</label>
                    <input type="range" class="form-range quick-progress-range" style="width: 140px;" min="0" max="100" step="5" value="${c.progress_pct}" data-course-id="${escapeHtml(c.id)}" aria-label="Update progress for ${escapeHtml(c.course_title)}">
                    ${!c.is_completed ? `<button type="button" class="btn btn-xs btn-outline-success py-0 px-2 btn-mark-course-complete" data-course-id="${escapeHtml(c.id)}">Mark 100% Complete</button>` : ""}
                  </div>
                  ${c.notes ? `<span class="text-muted">${escapeHtml(c.notes)}</span>` : ""}
                </div>
                ${c.is_completed && c.suggested_resume_line ? `
                  <div class="mt-2 p-2 bg-white rounded border small d-flex justify-content-between align-items-center gap-2">
                    <div><strong class="text-success">Resume Line:</strong> <span>${escapeHtml(c.suggested_resume_line)}</span></div>
                    <button type="button" class="btn btn-sm btn-outline-primary btn-copy-resume-line" data-resume-line="${escapeHtml(c.suggested_resume_line)}">Copy</button>
                  </div>` : ""}
              </div>
            `;
          }).join("") + "</div>";
        }
      }
    }

    async function refreshCourses() {
      if (root.getAttribute("data-authenticated") !== "true") return;
      try {
        const data = await apiRequest("/api/courses", { method: "GET" });
        renderSummary(data);
      } catch (err) {
        console.warn("Could not load courses:", err);
      }
    }

    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const courseId = editIdInput ? editIdInput.value.trim() : "";
        const payload = {
          course_title: titleInput ? titleInput.value.trim() : "",
          platform: platformInput ? platformInput.value.trim() : "",
          target_skill: skillInput ? skillInput.value.trim() : "",
          course_url: urlInput ? urlInput.value.trim() : "",
          progress_pct: progressNum ? parseInt(progressNum.value || "0", 10) : 0,
          notes: notesInput ? notesInput.value.trim() : "",
        };
        try {
          const url = courseId ? `/api/courses/${encodeURIComponent(courseId)}` : "/api/courses";
          const method = courseId ? "PATCH" : "POST";
          await apiRequest(url, { method, body: JSON.stringify(payload) });
          await refreshCourses();
          showAlert(courseId ? "Course updated and roadmap skill status refreshed." : "Course added to your tracker.", false);
          resetForm();
        } catch (err) {
          showAlert(err.message || "Could not save course.", true);
        }
      });
    }

    root.addEventListener("click", async (e) => {
      const filterBtn = e.target.closest(".btn-filter-courses");
      if (filterBtn) {
        root.querySelectorAll(".btn-filter-courses").forEach((b) => b.classList.remove("active"));
        filterBtn.classList.add("active");
        activeStatusFilter = filterBtn.getAttribute("data-status-filter") || "";
        await refreshCourses();
        return;
      }

      const editBtn = e.target.closest(".btn-edit-course");
      if (editBtn) {
        const cid = editBtn.getAttribute("data-course-id");
        const found = currentCourses.find((c) => c.id === cid);
        if (found) {
          if (editIdInput) editIdInput.value = found.id;
          if (titleInput) titleInput.value = found.course_title || "";
          if (platformInput) platformInput.value = found.platform || "";
          if (skillInput) skillInput.value = found.target_skill || "";
          if (urlInput) urlInput.value = found.course_url || "";
          if (notesInput) notesInput.value = found.notes || "";
          syncProgress(found.progress_pct || 0);
          if (saveBtnLabel) saveBtnLabel.textContent = "Update Course";
          if (cancelEditBtn) cancelEditBtn.classList.remove("d-none");
          if (titleInput) titleInput.focus();
        }
        return;
      }

      const delBtn = e.target.closest(".btn-delete-course");
      if (delBtn) {
        const cid = delBtn.getAttribute("data-course-id");
        try {
          await apiRequest(`/api/courses/${encodeURIComponent(cid)}`, { method: "DELETE" });
          await refreshCourses();
          showAlert("Course deleted.", false);
        } catch (err) {
          showAlert(err.message || "Could not delete course.", true);
        }
        return;
      }

      const completeBtn = e.target.closest(".btn-mark-course-complete");
      if (completeBtn) {
        const cid = completeBtn.getAttribute("data-course-id");
        try {
          await apiRequest(`/api/courses/${encodeURIComponent(cid)}`, {
            method: "PATCH",
            body: JSON.stringify({ progress_pct: 100 }),
          });
          await refreshCourses();
          showAlert("Course completed! Suggested resume line generated.", false);
        } catch (err) {
          showAlert(err.message || "Could not complete course.", true);
        }
      }
    });

    root.addEventListener("change", async (e) => {
      const range = e.target.closest(".quick-progress-range");
      if (!range) return;
      const cid = range.getAttribute("data-course-id");
      const pct = parseInt(range.value || "0", 10);
      try {
        await apiRequest(`/api/courses/${encodeURIComponent(cid)}`, {
          method: "PATCH",
          body: JSON.stringify({ progress_pct: pct }),
        });
        await refreshCourses();
      } catch (err) {
        showAlert(err.message || "Could not update progress.", true);
      }
    });

    refreshCourses();
  }

  // Dashboard roadmap inline course panel wiring
  const roadmapCard = document.getElementById("roadmapCourseTrackerCard");
  if (roadmapCard) {
    const quickForm = document.getElementById("roadmapQuickCourseForm");
    const statusMsg = document.getElementById("roadmapCourseStatusMsg");

    function updateRoadmapSkillBadges(skillMap) {
      document.querySelectorAll(".roadmap-skill-badge").forEach((badge) => {
        const sk = (badge.getAttribute("data-skill-name") || "").trim().toLowerCase();
        if (!sk) return;
        const entry = skillMap && skillMap[sk];
        const statusSpan = badge.querySelector(".roadmap-skill-course-state");
        if (!statusSpan) return;
        if (entry && entry.status === "completed") {
          badge.className = "badge bg-success-subtle text-success border border-success rounded-pill small py-1 px-2 roadmap-skill-badge";
          statusSpan.textContent = " • Completed";
        } else if (entry && entry.status === "in_progress") {
          badge.className = "badge bg-warning-subtle text-dark border border-warning rounded-pill small py-1 px-2 roadmap-skill-badge";
          statusSpan.textContent = ` • ${entry.max_progress_pct}%`;
        } else {
          badge.className = "badge bg-primary-subtle text-primary border rounded-pill small py-1 px-2 roadmap-skill-badge";
          statusSpan.textContent = "";
        }
      });
    }

    function renderRoadmapCoursesPanel(data) {
      const completed = Array.isArray(data.completed_courses) ? data.completed_courses : [];
      const courses = Array.isArray(data.courses) ? data.courses : [];
      const body = document.getElementById("roadmapCoursePanelList");
      const badge = document.getElementById("roadmapCourseCountBadge");
      if (badge) {
        badge.textContent = `${completed.length} Completed / ${courses.length} Total`;
      }
      updateRoadmapSkillBadges(data.skill_progress_map || {});
      if (!body) return;

      if (!courses.length) {
        body.innerHTML = '<p class="small text-muted mb-0">No courses tracked yet. Add a course to connect it to your roadmap skills and unlock resume lines on completion.</p>';
        return;
      }

      body.innerHTML = courses.map((c) => {
        const href = safeHref(c.course_url);
        return `
          <div class="p-2 px-3 bg-white rounded-3 border d-flex flex-column gap-1">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
              <div class="small">
                <strong class="text-dark">${escapeHtml(c.course_title)}</strong>
                ${c.platform ? `<span class="text-muted">(${escapeHtml(c.platform)})</span>` : ""}
                ${c.target_skill ? `<span class="badge bg-primary-subtle text-primary border rounded-pill ms-1">${escapeHtml(c.target_skill)}</span>` : ""}
                ${href ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer" class="ms-1 small"><i class="fa-solid fa-arrow-up-right-from-square"></i></a>` : ""}
              </div>
              <div class="d-flex align-items-center gap-2">
                <span class="badge rounded-pill ${c.is_completed ? "bg-success" : (c.progress_pct > 0 ? "bg-warning text-dark" : "bg-secondary")}">${c.progress_pct}%</span>
                ${!c.is_completed ? `<button type="button" class="btn btn-xs btn-outline-success py-0 px-2 roadmap-btn-complete-course" data-course-id="${escapeHtml(c.id)}">100%</button>` : ""}
                <button type="button" class="btn btn-xs btn-outline-danger py-0 px-2 roadmap-btn-delete-course" data-course-id="${escapeHtml(c.id)}" aria-label="Delete course">&times;</button>
              </div>
            </div>
            ${c.is_completed && c.suggested_resume_line ? `
              <div class="p-2 rounded bg-success-subtle border border-success-subtle small d-flex justify-content-between align-items-center gap-2">
                <span><strong class="text-success">Suggested Resume Line:</strong> ${escapeHtml(c.suggested_resume_line)}</span>
                <button type="button" class="btn btn-xs btn-outline-success py-0 px-2 text-nowrap btn-copy-resume-line" data-resume-line="${escapeHtml(c.suggested_resume_line)}">Copy</button>
              </div>` : ""}
          </div>
        `;
      }).join("");
    }

    async function syncRoadmapCourses() {
      try {
        const data = await apiRequest("/api/courses", { method: "GET" });
        renderRoadmapCoursesPanel(data);
      } catch (_) {}
    }

    if (quickForm) {
      quickForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const title = (document.getElementById("rmCourseTitle") || {}).value || "";
        const platform = (document.getElementById("rmCoursePlatform") || {}).value || "";
        const skill = (document.getElementById("rmCourseSkill") || {}).value || "";
        const url = (document.getElementById("rmCourseUrl") || {}).value || "";
        const pct = parseInt(((document.getElementById("rmCoursePct") || {}).value || "0"), 10);
        try {
          const data = await apiRequest("/api/courses", {
            method: "POST",
            body: JSON.stringify({
              course_title: title,
              platform,
              target_skill: skill,
              course_url: url,
              progress_pct: pct,
            }),
          });
          quickForm.reset();
          const refreshed = await apiRequest("/api/courses", { method: "GET" });
          renderRoadmapCoursesPanel(refreshed);
          if (statusMsg) {
            statusMsg.textContent = data.suggested_resume_line
              ? "Course completed & resume line ready below!"
              : "Course added and roadmap skills updated.";
            statusMsg.className = "small text-success fw-semibold";
            statusMsg.classList.remove("d-none");
          }
        } catch (err) {
          if (statusMsg) {
            statusMsg.textContent = err.message || "Could not save course.";
            statusMsg.className = "small text-danger";
            statusMsg.classList.remove("d-none");
          }
        }
      });
    }

    roadmapCard.addEventListener("click", async (e) => {
      const compBtn = e.target.closest(".roadmap-btn-complete-course");
      if (compBtn) {
        const cid = compBtn.getAttribute("data-course-id");
        try {
          await apiRequest(`/api/courses/${encodeURIComponent(cid)}`, {
            method: "PATCH",
            body: JSON.stringify({ progress_pct: 100 }),
          });
          await syncRoadmapCourses();
        } catch (_) {}
        return;
      }

      const delBtn = e.target.closest(".roadmap-btn-delete-course");
      if (delBtn) {
        const cid = delBtn.getAttribute("data-course-id");
        try {
          await apiRequest(`/api/courses/${encodeURIComponent(cid)}`, { method: "DELETE" });
          await syncRoadmapCourses();
        } catch (_) {}
      }
    });
  }
})();
