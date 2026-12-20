(function () {
  "use strict";

  const root = document.getElementById("roadmapSkillRefreshCard");
  if (!root) {
    return;
  }

  const csrfToken = root.dataset.csrfToken || "";
  const form = document.getElementById("roadmapSkillPracticeForm");
  const skillInput = document.getElementById("rmRefreshSkillName");
  const confidenceSelect = document.getElementById("rmRefreshConfidence");
  const dateInput = document.getElementById("rmRefreshDate");
  const notesInput = document.getElementById("rmRefreshNotes");
  const statusMsg = document.getElementById("rmRefreshStatusMsg");
  const dueList = document.getElementById("roadmapRefreshDueList");
  const dueBadge = document.getElementById("roadmapRefreshDueBadge");

  if (dateInput && !dateInput.value) {
    dateInput.value = new Date().toISOString().slice(0, 10);
  }

  function showStatus(message, isError) {
    if (!statusMsg) return;
    statusMsg.textContent = message;
    statusMsg.classList.remove("d-none", "text-success", "text-danger");
    statusMsg.classList.add(isError ? "text-danger" : "text-success");
  }

  function updateBadgesFromMap(byKey) {
    document.querySelectorAll(".roadmap-skill-badge").forEach((badge) => {
      const name = badge.getAttribute("data-skill-name") || "";
      const key = name.trim().replace(/\s+/g, " ").toLowerCase();
      const info = byKey ? byKey[key] : null;
      const metaEl = badge.querySelector(".roadmap-skill-refresh-state");
      if (!metaEl) return;
      if (info) {
        const statusText =
          info.missed_days > 0
            ? `Overdue ${info.missed_days}d`
            : info.is_due
            ? "Refresh today"
            : `Next: ${info.next_review_date}`;
        metaEl.textContent = ` · Conf ${info.confidence_rating}/5 · ${statusText}`;
      }
    });
  }

  function renderProposal(proposal) {
    if (!proposal) return;
    if (dueBadge) {
      const totalDue = Number(proposal.total_due || 0);
      const overdue = Number(proposal.overdue_count || 0);
      dueBadge.textContent =
        overdue > 0
          ? `${totalDue} Due (${overdue} Overdue)`
          : `${totalDue} Due Today`;
      dueBadge.className =
        totalDue > 0
          ? "badge bg-warning-subtle text-dark border border-warning px-3 py-2 rounded-pill fw-bold"
          : "badge bg-success-subtle text-success border border-success-subtle px-3 py-2 rounded-pill fw-bold";
    }

    if (dueList) {
      dueList.innerHTML = "";
      const dueItems = Array.isArray(proposal.due_today) ? proposal.due_today : [];
      if (dueItems.length === 0) {
        const emptyEl = document.createElement("p");
        emptyEl.className = "small text-muted mb-0";
        emptyEl.textContent =
          "All logged roadmap skills are fresh. Click any roadmap skill badge below or log practice above to track its spaced schedule.";
        dueList.appendChild(emptyEl);
      } else {
        dueItems.forEach((item) => {
          const row = document.createElement("div");
          row.className =
            "p-2 px-3 bg-white rounded-3 border d-flex flex-wrap justify-content-between align-items-center gap-2";

          const left = document.createElement("div");
          left.className = "small";

          const title = document.createElement("strong");
          title.className = "text-dark me-2";
          title.textContent = item.skill_name;
          left.appendChild(title);

          const confBadge = document.createElement("span");
          confBadge.className =
            "badge bg-primary-subtle text-primary border rounded-pill me-1";
          confBadge.textContent = `Confidence ${item.confidence_rating}/5`;
          left.appendChild(confBadge);

          const meta = document.createElement("span");
          meta.className = "text-muted ms-1";
          const overdueText =
            item.missed_days > 0
              ? `Missed by ${item.missed_days} day(s)`
              : "Due today";
          meta.textContent = `Last practised: ${item.last_practised_date} · ${overdueText}`;
          left.appendChild(meta);

          const quickBtn = document.createElement("button");
          quickBtn.type = "button";
          quickBtn.className =
            "btn btn-xs btn-outline-success py-0 px-2 text-nowrap";
          quickBtn.textContent = "Practised Today";
          quickBtn.addEventListener("click", function () {
            if (skillInput) skillInput.value = item.skill_name;
            if (confidenceSelect)
              confidenceSelect.value = String(item.confidence_rating || 3);
            if (dateInput) dateInput.value = new Date().toISOString().slice(0, 10);
            submitPractice({
              skill_name: item.skill_name,
              confidence_rating: Number(item.confidence_rating || 3),
              practised_date: dateInput ? dateInput.value : undefined,
              notes: "",
            });
          });

          row.appendChild(left);
          row.appendChild(quickBtn);
          dueList.appendChild(row);
        });
      }
    }

    if (proposal.by_skill_key) {
      updateBadgesFromMap(proposal.by_skill_key);
    }
  }

  async function submitPractice(payload) {
    try {
      const resp = await fetch("/api/roadmap/skills/practice", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (!resp.ok || !data.success) {
        showStatus(data.error || "Could not record skill practice.", true);
        return;
      }
      const saved = data.skill || {};
      showStatus(
        `Saved ${saved.skill_name}: next refresh scheduled for ${saved.next_review_date} (+${saved.interval_days}d).`,
        false
      );
      if (notesInput) notesInput.value = "";
      renderProposal(data.proposal);
    } catch (err) {
      showStatus("Network error while saving practice session.", true);
    }
  }

  if (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (!skillInput || !skillInput.value.trim()) {
        showStatus("Enter a roadmap skill name first.", true);
        return;
      }
      submitPractice({
        skill_name: skillInput.value.trim(),
        confidence_rating: confidenceSelect ? Number(confidenceSelect.value) : 3,
        practised_date: dateInput && dateInput.value ? dateInput.value : undefined,
        notes: notesInput ? notesInput.value.trim() : "",
      });
    });
  }

  document.querySelectorAll(".roadmap-skill-badge").forEach((badge) => {
    badge.style.cursor = "pointer";
    badge.title = "Click to log practice & confidence for this roadmap skill";
    badge.addEventListener("click", function () {
      const name = badge.getAttribute("data-skill-name");
      if (name && skillInput) {
        skillInput.value = name;
        skillInput.focus();
      }
    });
  });

  document.querySelectorAll(".btn-quick-log-refresh").forEach((btn) => {
    btn.addEventListener("click", function () {
      const skillName = btn.getAttribute("data-skill-name");
      const rating = Number(btn.getAttribute("data-confidence") || 3);
      if (skillName) {
        submitPractice({
          skill_name: skillName,
          confidence_rating: rating,
          practised_date: new Date().toISOString().slice(0, 10),
        });
      }
    });
  });
})();
