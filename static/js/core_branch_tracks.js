(function () {
  "use strict";

  function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getActiveTrackId() {
    var activeBtn = document.querySelector(".cbt-track-btn.active");
    if (activeBtn) return activeBtn.getAttribute("data-track-id");
    var selectEl = document.getElementById("cbtTrackSelect");
    return selectEl ? selectEl.value : "";
  }

  function renderPlanResults(data) {
    var container = document.getElementById("cbtResultsContainer");
    if (!container || !data || !data.skill_gap_analysis) return;

    var gap = data.skill_gap_analysis;
    var roadmap = data.roadmap || {};
    var matchedHtml = (gap.matched_skills || []).length
      ? gap.matched_skills
          .map(function (s) {
            return '<span class="badge bg-success-subtle text-success border border-success-subtle">' + escapeHtml(s) + "</span>";
          })
          .join(" ")
      : '<span class="text-muted small">None matched yet — add your lab/course skills above.</span>';

    var missingHtml = (gap.skill_gaps || []).length
      ? gap.skill_gaps
          .map(function (item) {
            return (
              '<li class="list-group-item d-flex justify-content-between align-items-start gap-2">' +
              '<div><div class="fw-semibold small">' +
              escapeHtml(item.skill) +
              '</div><div class="text-muted" style="font-size:0.8rem;">' +
              escapeHtml(item.project_suggestion) +
              "</div></div>" +
              '<span class="badge bg-' +
              (item.priority === "High" ? "danger" : "warning text-dark") +
              ' rounded-pill">' +
              escapeHtml(item.priority) +
              "</span></li>"
            );
          })
          .join("")
      : '<li class="list-group-item text-success small fw-semibold">All listed track skills matched! Focus on mock interviews and past papers.</li>';

    var planWeeksHtml = "";
    if (roadmap.is_zero_missing && roadmap.congratulatory_message) {
      planWeeksHtml = '<div class="alert alert-success small mb-0">' + escapeHtml(roadmap.congratulatory_message) + "</div>";
    } else if (Array.isArray(roadmap.plan) && roadmap.plan.length) {
      planWeeksHtml = roadmap.plan
        .map(function (wk) {
          var topicsHtml = (wk.topics || [])
            .map(function (t) {
              return "<li>" + escapeHtml(t) + "</li>";
            })
            .join("");
          return (
            '<div class="border rounded-3 p-3 bg-white mb-2">' +
            '<div class="d-flex justify-content-between align-items-center mb-1">' +
            '<strong class="text-primary small">' +
            escapeHtml(wk.week) +
            ": " +
            escapeHtml((wk.skills || []).join(", ")) +
            "</strong>" +
            '<span class="badge bg-light text-secondary border">' +
            escapeHtml(wk.estimated_hours) +
            " hrs</span></div>" +
            '<ul class="small mb-1 ps-3">' +
            topicsHtml +
            "</ul>" +
            '<div class="small text-muted"><strong>Practice:</strong> ' +
            escapeHtml(wk.practice_task) +
            "</div></div>"
          );
        })
        .join("");
    }

    container.innerHTML =
      '<div class="border rounded-4 p-3 p-md-4 bg-light mt-3">' +
      '<div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">' +
      '<div><h3 class="h6 fw-bold mb-0">' +
      escapeHtml(data.track_name) +
      " — Skill Gap &amp; Roadmap</h3>" +
      '<div class="small text-muted">Target Role: ' +
      escapeHtml(data.target_role) +
      " · Verdict: " +
      escapeHtml(gap.readiness_verdict) +
      "</div></div>" +
      '<span class="badge bg-primary fs-6 rounded-pill px-3">' +
      escapeHtml(gap.match_percentage) +
      "% Match</span></div>" +
      '<div class="mb-3"><div class="small fw-semibold text-secondary mb-1">Matched Branch Skills</div><div class="d-flex flex-wrap gap-1">' +
      matchedHtml +
      "</div></div>" +
      '<div class="row g-3">' +
      '<div class="col-lg-5"><div class="small fw-semibold text-secondary mb-2">Priority Skill Gaps</div><ul class="list-group list-group-flush border rounded-3 bg-white">' +
      missingHtml +
      "</ul></div>" +
      '<div class="col-lg-7"><div class="small fw-semibold text-secondary mb-2">Personalized Preparation Roadmap</div>' +
      planWeeksHtml +
      "</div></div></div>";
    container.classList.remove("d-none");
  }

  function initCoreBranchTracks() {
    var generateBtn = document.getElementById("btnGenerateBranchPlan");
    if (generateBtn) {
      generateBtn.addEventListener("click", async function () {
        var trackId = getActiveTrackId();
        var skillsInput = document.getElementById("cbtSkillsInput");
        var weeksInput = document.getElementById("cbtWeeksInput");
        var hoursInput = document.getElementById("cbtHoursInput");
        var statusEl = document.getElementById("cbtStatusMessage");

        var csrfToken = getCsrfToken();
        var headers = { "Content-Type": "application/json" };
        if (csrfToken) headers["X-CSRFToken"] = csrfToken;

        generateBtn.disabled = true;
        if (statusEl) statusEl.textContent = "Building branch skill gaps and roadmap...";

        try {
          var res = await fetch("/api/core-branch-tracks/roadmap", {
            method: "POST",
            headers: headers,
            body: JSON.stringify({
              track_id: trackId,
              skills: skillsInput ? skillsInput.value : "",
              weeks: weeksInput ? parseInt(weeksInput.value, 10) || 6 : 6,
              hours_per_week: hoursInput ? parseInt(hoursInput.value, 10) || 10 : 10,
            }),
          });
          var data = await res.json();
          if (data && data.success) {
            renderPlanResults(data);
            if (statusEl) statusEl.textContent = "";
          } else if (statusEl) {
            statusEl.textContent = (data && data.error) || "Could not build roadmap.";
          }
        } catch (err) {
          if (statusEl) statusEl.textContent = "Network error generating branch roadmap.";
        } finally {
          generateBtn.disabled = false;
        }
      });
    }

    document.querySelectorAll(".cbt-toggle-hint-btn").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = this.getAttribute("data-hint-id");
        var hintEl = targetId ? document.getElementById(targetId) : null;
        if (!hintEl) return;
        hintEl.classList.toggle("d-none");
        this.textContent = hintEl.classList.contains("d-none") ? "Show Answer Hint" : "Hide Answer Hint";
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initCoreBranchTracks);
  } else {
    initCoreBranchTracks();
  }
})();
