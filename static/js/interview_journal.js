(function () {
  "use strict";

  const root = document.getElementById("interviewJournalRoot");
  if (!root) {
    return;
  }

  const csrfToken = root.dataset.csrfToken || "";
  const form = document.getElementById("postInterviewJournalForm");
  const dateInput = document.getElementById("journalDate");
  const monthInput = document.getElementById("journalMonthFilter");
  const feedbackEl = document.getElementById("journalFormFeedback");
  const summaryLabel = document.getElementById("summaryMonthLabel");
  const totalEntriesEl = document.getElementById("summaryTotalEntries");
  const repeatedCountEl = document.getElementById("summaryRepeatedCount");
  const questionsCountEl = document.getElementById("summaryQuestionsCount");
  const themesContainer = document.getElementById("monthlyThemesContainer");
  const aiSummaryBox = document.getElementById("journalAiSummaryBox");
  const entriesList = document.getElementById("journalEntriesList");
  const aiSummaryBtn = document.getElementById("btnGenerateAiJournalSummary");
  const exportMdLink = document.getElementById("btnExportJournalMd");
  const exportJsonLink = document.getElementById("btnExportJournalJson");

  if (dateInput && !dateInput.value) {
    dateInput.value = new Date().toISOString().slice(0, 10);
  }

  function showFormFeedback(msg, isError) {
    if (!feedbackEl) return;
    feedbackEl.textContent = msg;
    feedbackEl.classList.remove("d-none", "text-danger", "text-success");
    feedbackEl.classList.add(isError ? "text-danger" : "text-success");
  }

  function updateExportLinks(monthVal) {
    const suffix = monthVal ? `&month=${encodeURIComponent(monthVal)}` : "";
    if (exportMdLink) exportMdLink.href = `/api/interview-journal/export?format=markdown${suffix}`;
    if (exportJsonLink) exportJsonLink.href = `/api/interview-journal/export?format=json${suffix}`;
  }

  function renderSummary(summary) {
    if (!summary) return;
    if (summaryLabel) summaryLabel.textContent = summary.month || "";
    if (monthInput && summary.month) monthInput.value = summary.month;
    updateExportLinks(summary.month);

    if (totalEntriesEl) totalEntriesEl.textContent = String(summary.total_entries || 0);
    if (repeatedCountEl) repeatedCountEl.textContent = String(summary.repeated_themes_count || 0);
    if (questionsCountEl) questionsCountEl.textContent = String(summary.total_questions_remembered || 0);

    if (themesContainer) {
      themesContainer.innerHTML = "";
      const themes = Array.isArray(summary.themes) ? summary.themes : [];
      if (themes.length === 0) {
        const empty = document.createElement("p");
        empty.className = "small text-muted mb-0";
        empty.textContent = `No entries recorded for ${summary.month || "this month"} yet.`;
        themesContainer.appendChild(empty);
      } else {
        themes.forEach((t) => {
          const badge = document.createElement("span");
          badge.className = t.repeated
            ? "badge bg-warning-subtle text-dark border border-warning rounded-pill px-3 py-2"
            : "badge bg-light text-secondary border rounded-pill px-3 py-2";
          badge.textContent = `${t.theme} × ${t.count}${t.repeated ? " (Repeated)" : ""}`;
          themesContainer.appendChild(badge);
        });
      }
    }

    if (aiSummaryBox) {
      aiSummaryBox.innerHTML = "";
      if (summary.ai_summary) {
        aiSummaryBox.classList.remove("d-none");
        const head = document.createElement("div");
        head.className = "fw-bold small text-primary mb-1";
        head.textContent = summary.ai_summary.headline || "Monthly AI Summary";
        aiSummaryBox.appendChild(head);

        const actions = Array.isArray(summary.ai_summary.action_plan)
          ? summary.ai_summary.action_plan
          : [];
        if (actions.length > 0) {
          const ul = document.createElement("ul");
          ul.className = "small mb-0 ps-3";
          actions.forEach((act) => {
            const li = document.createElement("li");
            li.textContent = act;
            ul.appendChild(li);
          });
          aiSummaryBox.appendChild(ul);
        }
      } else if (summary.ai_summary_status === "ai_not_configured" || summary.ai_summary_status === "fallback") {
        aiSummaryBox.classList.remove("d-none");
        const msg = document.createElement("div");
        msg.className = "small text-muted";
        msg.textContent = "AI summary is unavailable right now; repeated theme counts above remain up to date.";
        aiSummaryBox.appendChild(msg);
      } else {
        aiSummaryBox.classList.add("d-none");
      }
    }
  }

  function renderEntries(entries) {
    if (!entriesList) return;
    entriesList.innerHTML = "";
    const items = Array.isArray(entries) ? entries : [];
    if (items.length === 0) {
      const empty = document.createElement("p");
      empty.className = "small text-muted mb-0";
      empty.textContent = "No reflection entries logged yet for this month.";
      entriesList.appendChild(empty);
      return;
    }

    items.forEach((entry) => {
      const card = document.createElement("article");
      card.className = "p-3 rounded-3 border bg-white";
      card.setAttribute("data-entry-id", entry.id);

      const top = document.createElement("div");
      top.className = "d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2";

      const meta = document.createElement("div");
      const title = document.createElement("strong");
      title.className = "text-dark me-1";
      title.textContent = entry.company_name || "Interview Session";
      meta.appendChild(title);

      const rBadge = document.createElement("span");
      rBadge.className = "badge bg-info-subtle text-info border rounded-pill me-1";
      rBadge.textContent = entry.round_type;
      meta.appendChild(rBadge);

      const oBadge = document.createElement("span");
      oBadge.className = "badge bg-secondary-subtle text-secondary border rounded-pill me-2";
      oBadge.textContent = String(entry.outcome || "completed");
      meta.appendChild(oBadge);

      const dt = document.createElement("span");
      dt.className = "text-muted small";
      dt.textContent = entry.interview_date || "";
      meta.appendChild(dt);

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-xs btn-outline-danger py-0 px-2 btn-delete-journal-entry";
      delBtn.setAttribute("data-entry-id", entry.id);
      delBtn.setAttribute("aria-label", "Delete journal entry");
      delBtn.textContent = "×";
      delBtn.addEventListener("click", () => deleteEntry(entry.id));

      top.appendChild(meta);
      top.appendChild(delBtn);
      card.appendChild(top);

      const well = document.createElement("div");
      well.className = "small mb-1";
      const wellLabel = document.createElement("strong");
      wellLabel.className = "text-success me-1";
      wellLabel.textContent = "Went well:";
      well.appendChild(wellLabel);
      well.appendChild(document.createTextNode(entry.what_went_well || ""));
      card.appendChild(well);

      const imp = document.createElement("div");
      imp.className = "small mb-1";
      const impLabel = document.createElement("strong");
      impLabel.className = "text-warning-emphasis me-1";
      impLabel.textContent = "To improve:";
      imp.appendChild(impLabel);
      imp.appendChild(document.createTextNode(entry.what_to_improve || ""));
      card.appendChild(imp);

      const questions = Array.isArray(entry.questions_remembered) ? entry.questions_remembered : [];
      if (questions.length > 0) {
        const qWrap = document.createElement("div");
        qWrap.className = "small mb-1";
        const qHead = document.createElement("strong");
        qHead.textContent = "Questions remembered:";
        qWrap.appendChild(qHead);
        const ul = document.createElement("ul");
        ul.className = "mb-1 ps-3";
        questions.forEach((q) => {
          const li = document.createElement("li");
          li.textContent = q;
          ul.appendChild(li);
        });
        qWrap.appendChild(ul);
        card.appendChild(qWrap);
      }

      const entryThemes = Array.isArray(entry.themes) ? entry.themes : [];
      if (entryThemes.length > 0) {
        const tRow = document.createElement("div");
        tRow.className = "d-flex flex-wrap gap-1 mt-2";
        entryThemes.forEach((th) => {
          const pill = document.createElement("span");
          pill.className = "badge bg-light text-secondary border rounded-pill small";
          pill.textContent = th;
          tRow.appendChild(pill);
        });
        card.appendChild(tRow);
      }

      entriesList.appendChild(card);
    });
  }

  async function refreshJournal(includeAi) {
    const monthVal = monthInput ? monthInput.value.trim() : "";
    const params = new URLSearchParams();
    if (monthVal) params.set("month", monthVal);
    if (includeAi) params.set("ai_summary", "1");

    const resp = await fetch(`/api/interview-journal?${params.toString()}`, {
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    const data = await resp.json();
    if (resp.ok && data.success) {
      renderSummary(data.summary);
      renderEntries(data.entries);
    }
  }

  async function deleteEntry(entryId) {
    if (!entryId) return;
    const resp = await fetch(`/api/interview-journal/${encodeURIComponent(entryId)}`, {
      method: "DELETE",
      headers: {
        "X-CSRFToken": csrfToken,
        "X-Requested-With": "XMLHttpRequest",
      },
    });
    if (resp.ok) {
      refreshJournal(false);
    }
  }

  if (form) {
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      const payload = {
        company_name: document.getElementById("journalCompany")?.value || "",
        interview_date: dateInput?.value || "",
        round_type: document.getElementById("journalRoundType")?.value || "",
        outcome: document.getElementById("journalOutcome")?.value || "completed",
        questions_remembered: document.getElementById("journalQuestions")?.value || "",
        what_went_well: document.getElementById("journalWentWell")?.value || "",
        what_to_improve: document.getElementById("journalToImprove")?.value || "",
        themes: document.getElementById("journalThemes")?.value || "",
      };

      const resp = await fetch("/api/interview-journal", {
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
        showFormFeedback(data.error || "Could not save journal entry.", true);
        return;
      }
      showFormFeedback("Saved reflection entry to your private journal.", false);
      form.reset();
      if (dateInput) dateInput.value = data.entry?.interview_date || new Date().toISOString().slice(0, 10);
      if (monthInput && data.entry?.entry_month) monthInput.value = data.entry.entry_month;
      refreshJournal(false);
    });
  }

  if (monthInput) {
    monthInput.addEventListener("change", () => refreshJournal(false));
  }

  if (aiSummaryBtn) {
    aiSummaryBtn.addEventListener("click", () => refreshJournal(true));
  }

  document.querySelectorAll(".btn-delete-journal-entry").forEach((btn) => {
    btn.addEventListener("click", () => deleteEntry(btn.getAttribute("data-entry-id")));
  });
})();
