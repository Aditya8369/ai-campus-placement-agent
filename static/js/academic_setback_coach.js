/*
 * Session-only Academic Setback Answer Coach (#2323)
 * --------------------------------------------------
 * - Strictly in-memory: never persists inputs to browser storage,
 *   cookies, or server storage.
 * - Uses DOM textContent / createElement exclusively (zero HTML injection).
 */
(function () {
  "use strict";

  const form = document.getElementById("academicSetbackForm");
  if (!form) return;

  const situationRadios = document.querySelectorAll('input[name="setbackSituation"]');
  const backlogFields = document.getElementById("situationFieldsBacklog");
  const gapFields = document.getElementById("situationFieldsGap");
  const lowScoreFields = document.getElementById("situationFieldsLowScore");

  const inputBacklogStatus = document.getElementById("factBacklogStatus");
  const inputSubjectCount = document.getElementById("factSubjectOrCount");
  const inputTimelineExam = document.getElementById("factTimelineOrNextExam");
  const inputGapDates = document.getElementById("factGapDates");
  const inputScoreScale = document.getElementById("factScoreWithScale");

  const inputWhatHappened = document.getElementById("factWhatHappened");
  const inputWhatChanged = document.getElementById("factWhatChanged");
  const inputEvidence = document.getElementById("factEvidence");
  const inputUseAi = document.getElementById("toggleUseAiPolish");

  const btnClear = document.getElementById("btnClearSetbackForm");
  const btnCopyDraft = document.getElementById("btnCopySetbackDraft");
  const copyFeedback = document.getElementById("setbackCopyFeedback");
  const errorBox = document.getElementById("setbackErrorAlert");
  const resultPanel = document.getElementById("setbackResultPanel");

  const missingBox = document.getElementById("setbackMissingBox");
  const missingList = document.getElementById("setbackMissingList");
  const draftParagraph = document.getElementById("setbackConciseDraft");
  const draftSourceBadge = document.getElementById("setbackSourceBadge");
  const cardWhatHappened = document.getElementById("structWhatHappened");
  const badgeWhatHappened = document.getElementById("badgeWhatHappened");
  const cardWhatChanged = document.getElementById("structWhatChanged");
  const badgeWhatChanged = document.getElementById("badgeWhatChanged");
  const cardEvidence = document.getElementById("structEvidence");
  const badgeEvidence = document.getElementById("badgeEvidence");
  const followupText = document.getElementById("setbackFollowupQuestion");
  const followupTip = document.getElementById("setbackFollowupTip");

  function selectedSituation() {
    const checked = document.querySelector('input[name="setbackSituation"]:checked');
    return checked ? checked.value : "backlog";
  }

  function syncSituationFields() {
    const sit = selectedSituation();
    if (backlogFields) backlogFields.classList.toggle("d-none", sit !== "backlog");
    if (gapFields) gapFields.classList.toggle("d-none", sit !== "gap");
    if (lowScoreFields) lowScoreFields.classList.toggle("d-none", sit !== "low_score");
  }

  situationRadios.forEach((radio) => {
    radio.addEventListener("change", syncSituationFields);
  });
  syncSituationFields();

  function setStatusBadge(el, provided) {
    if (!el) return;
    el.textContent = provided ? "Fact provided" : "Missing info";
    el.className = provided
      ? "badge bg-success-subtle text-success border border-success-subtle rounded-pill"
      : "badge bg-warning-subtle text-warning-emphasis border border-warning-subtle rounded-pill";
  }

  function renderResult(data) {
    if (!resultPanel) return;
    resultPanel.classList.remove("d-none");

    const structure = data.structure || {};
    const wh = structure.what_happened || {};
    const wc = structure.what_changed || {};
    const ev = structure.evidence_of_improvement || {};

    if (cardWhatHappened) cardWhatHappened.textContent = wh.text || "";
    setStatusBadge(badgeWhatHappened, Boolean(wh.provided));

    if (cardWhatChanged) cardWhatChanged.textContent = wc.text || "";
    setStatusBadge(badgeWhatChanged, Boolean(wc.provided));

    if (cardEvidence) cardEvidence.textContent = ev.text || "";
    setStatusBadge(badgeEvidence, Boolean(ev.provided));

    if (draftParagraph) draftParagraph.textContent = data.concise_draft || "";
    if (draftSourceBadge) {
      draftSourceBadge.textContent =
        data.source === "ai_grounded"
          ? "AI-polished (fact-verified, zero invented facts)"
          : "Strictly fact-grounded draft (zero invented facts)";
    }

    if (followupText) followupText.textContent = data.follow_up_question || "";
    if (followupTip) followupTip.textContent = data.how_to_handle_followup || "";

    const missingItems = Array.isArray(data.missing_information) ? data.missing_information : [];
    if (missingBox && missingList) {
      missingList.replaceChildren();
      if (missingItems.length > 0) {
        missingBox.classList.remove("d-none");
        missingItems.forEach((item) => {
          const li = document.createElement("li");
          const strong = document.createElement("strong");
          strong.textContent = String(item.label || item.field || "Detail") + ": ";
          li.appendChild(strong);
          li.appendChild(document.createTextNode(String(item.reason || "")));
          missingList.appendChild(li);
        });
      } else {
        missingBox.classList.add("d-none");
      }
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (errorBox) {
      errorBox.classList.add("d-none");
      errorBox.textContent = "";
    }

    const situation = selectedSituation();
    const facts = {
      what_happened: inputWhatHappened ? inputWhatHappened.value : "",
      what_changed: inputWhatChanged ? inputWhatChanged.value : "",
      evidence_of_improvement: inputEvidence ? inputEvidence.value : "",
    };

    if (situation === "backlog") {
      facts.backlog_status = inputBacklogStatus ? inputBacklogStatus.value : "";
      facts.subject_or_count = inputSubjectCount ? inputSubjectCount.value : "";
      facts.timeline_or_next_exam = inputTimelineExam ? inputTimelineExam.value : "";
    } else if (situation === "gap") {
      facts.gap_duration_or_dates = inputGapDates ? inputGapDates.value : "";
    } else if (situation === "low_score") {
      facts.score_with_scale = inputScoreScale ? inputScoreScale.value : "";
    }

    try {
      const resp = await fetch("/api/interview/academic-questions/draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          situation,
          facts,
          use_ai: Boolean(inputUseAi && inputUseAi.checked),
        }),
      });
      const payload = await resp.json();
      if (!resp.ok || !payload.success) {
        if (errorBox) {
          errorBox.textContent = payload.error || "Could not generate grounded answer structure.";
          errorBox.classList.remove("d-none");
        }
        return;
      }
      renderResult(payload);
    } catch (_err) {
      if (errorBox) {
        errorBox.textContent = "Network error generating answer draft. Your inputs were not saved.";
        errorBox.classList.remove("d-none");
      }
    }
  });

  if (btnClear) {
    btnClear.addEventListener("click", () => {
      form.reset();
      syncSituationFields();
      if (resultPanel) resultPanel.classList.add("d-none");
      if (errorBox) {
        errorBox.classList.add("d-none");
        errorBox.textContent = "";
      }
      if (copyFeedback) copyFeedback.textContent = "";
    });
  }

  if (btnCopyDraft && draftParagraph) {
    btnCopyDraft.addEventListener("click", async () => {
      const text = draftParagraph.textContent || "";
      if (!text) return;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement("textarea");
          ta.value = text;
          ta.setAttribute("readonly", "");
          ta.style.position = "absolute";
          ta.style.left = "-9999px";
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }
        if (copyFeedback) copyFeedback.textContent = "Copied!";
      } catch (_err) {
        if (copyFeedback) copyFeedback.textContent = "Copy failed";
      }
    });
  }
})();
