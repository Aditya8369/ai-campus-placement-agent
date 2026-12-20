(function () {
  "use strict";

  function cleanText(value, maxLen) {
    if (!value) {
      return "";
    }
    const normalized = String(value).trim().replace(/\s+/g, " ");
    return normalized.slice(0, maxLen || 160);
  }

  function composeAdjustmentEmail(catalogItems, options) {
    const opts = options || {};
    const byId = new Map();
    (catalogItems || []).forEach((item) => {
      if (item && item.id) {
        byId.set(item.id, item);
      }
    });

    const chosen = [];
    const seen = new Set();
    (opts.selectedIds || []).forEach((rawId) => {
      const id = String(rawId || "").trim();
      if (byId.has(id) && !seen.has(id)) {
        seen.add(id);
        chosen.push(byId.get(id));
      }
    });

    const recipient = cleanText(opts.recipientName, 80) || "Recruiting Team";
    const company = cleanText(opts.companyName, 100);
    const role = cleanText(opts.roleTitle, 100);
    const stage = cleanText(opts.interviewStage, 100) || "upcoming interview/assessment process";
    const sender = cleanText(opts.studentName, 80) || "[Your Name]";
    const note = cleanText(opts.practicalNote, 260);

    const contextParts = [];
    if (role) {
      contextParts.push(role);
    }
    if (company) {
      contextParts.push(company);
    }
    const subjectContext = contextParts.join(" - ") || "Interview Process";
    const subject = "Request for Interview Adjustment - " + subjectContext;

    let introTarget = role ? " for the " + role + " role" : "";
    if (company) {
      introTarget += " at " + company;
    }

    const lines = [
      "Dear " + recipient + ",",
      "",
      "Thank you for inviting me to participate in the " +
        stage +
        introTarget +
        ". I am looking forward to speaking with your team.",
      "",
    ];

    if (chosen.length > 0) {
      lines.push(
        "To ensure I can participate smoothly and demonstrate my abilities fairly, " +
          "I would like to kindly request the following practical adjustment(s):"
      );
      chosen.forEach((item) => {
        lines.push("- " + item.title + ": " + item.email_phrase);
      });
    } else {
      lines.push(
        "I am writing to inquire about requesting a practical format or access adjustment " +
          "for the upcoming assessment so I can participate fairly."
      );
    }

    if (note) {
      lines.push("", "Additional logistical context: " + note);
    }

    lines.push(
      "",
      "Please let me know what works best for your process or if any advance scheduling " +
        "details are needed from my side.",
      "",
      "Best regards,",
      sender
    );

    return {
      subject: subject,
      body: lines.join("\n"),
      selectedIds: chosen.map((item) => item.id),
      disclosureRequired: false,
    };
  }

  function initAdjustmentsBuilder() {
    if (typeof document === "undefined") {
      return;
    }

    const form = document.getElementById("adjustmentsBuilderForm");
    const catalogEl = document.getElementById("adjustmentsCatalogData");
    if (!form || !catalogEl) {
      return;
    }

    let catalogItems = [];
    try {
      catalogItems = JSON.parse(catalogEl.textContent || "[]");
    } catch (e) {
      catalogItems = [];
    }

    const checkboxes = Array.from(document.querySelectorAll(".adjustment-need-checkbox"));
    const recipientInput = document.getElementById("recipientNameInput");
    const stageSelect = document.getElementById("interviewStageSelect");
    const companyInput = document.getElementById("companyNameInput");
    const roleInput = document.getElementById("roleTitleInput");
    const studentInput = document.getElementById("studentNameInput");
    const noteInput = document.getElementById("practicalNoteInput");
    const subjectInput = document.getElementById("emailSubjectInput");
    const bodyTextarea = document.getElementById("emailBodyTextarea");
    const btnRegenerate = document.getElementById("btnRegenerateDraft");
    const btnClear = document.getElementById("btnClearAdjustmentForm");
    const btnCopy = document.getElementById("btnCopyAdjustmentEmail");
    const feedbackEl = document.getElementById("adjustmentActionFeedback");
    const liveRegion = document.getElementById("adjustmentsLiveRegion");

    let userEditedSubject = false;
    let userEditedBody = false;

    function announce(message) {
      if (feedbackEl) {
        feedbackEl.textContent = message;
      }
      if (liveRegion) {
        liveRegion.textContent = message;
      }
    }

    function readOptions() {
      const selectedIds = checkboxes.filter((cb) => cb.checked).map((cb) => cb.value);
      return {
        selectedIds: selectedIds,
        recipientName: recipientInput ? recipientInput.value : "",
        interviewStage: stageSelect ? stageSelect.value : "",
        companyName: companyInput ? companyInput.value : "",
        roleTitle: roleInput ? roleInput.value : "",
        studentName: studentInput ? studentInput.value : "",
        practicalNote: noteInput ? noteInput.value : "",
      };
    }

    function updateDraft(forceOverwrite) {
      const draft = composeAdjustmentEmail(catalogItems, readOptions());
      if (subjectInput && (forceOverwrite || !userEditedSubject)) {
        subjectInput.value = draft.subject;
      }
      if (bodyTextarea && (forceOverwrite || !userEditedBody)) {
        bodyTextarea.value = draft.body;
      }
      if (forceOverwrite) {
        userEditedSubject = false;
        userEditedBody = false;
      }
      announce(
        "Email draft updated for " +
          draft.selectedIds.length +
          " selected adjustment" +
          (draft.selectedIds.length === 1 ? "." : "s.")
      );
    }

    checkboxes.forEach((cb) => {
      cb.addEventListener("change", () => updateDraft(true));
    });

    [recipientInput, stageSelect, companyInput, roleInput, studentInput, noteInput].forEach(
      (field) => {
        if (field) {
          field.addEventListener("input", () => updateDraft(false));
          field.addEventListener("change", () => updateDraft(false));
        }
      }
    );

    if (subjectInput) {
      subjectInput.addEventListener("input", () => {
        userEditedSubject = true;
      });
    }
    if (bodyTextarea) {
      bodyTextarea.addEventListener("input", () => {
        userEditedBody = true;
      });
    }

    if (btnRegenerate) {
      btnRegenerate.addEventListener("click", () => {
        updateDraft(true);
        announce("Email draft regenerated from selected needs.");
      });
    }

    if (btnClear) {
      btnClear.addEventListener("click", () => {
        checkboxes.forEach((cb) => {
          cb.checked = false;
        });
        [recipientInput, companyInput, roleInput, studentInput, noteInput].forEach((field) => {
          if (field) {
            field.value = "";
          }
        });
        if (stageSelect) {
          stageSelect.selectedIndex = 0;
        }
        updateDraft(true);
        announce("All selections and fields cleared. Nothing has been saved.");
      });
    }

    if (btnCopy) {
      btnCopy.addEventListener("click", () => {
        const subjectText = subjectInput ? subjectInput.value.trim() : "";
        const bodyText = bodyTextarea ? bodyTextarea.value.trim() : "";
        const fullText = (subjectText ? "Subject: " + subjectText + "\n\n" : "") + bodyText;
        if (!fullText) {
          return;
        }
        if (typeof copyToClipboard === "function") {
          copyToClipboard(fullText, btnCopy, "Copied!");
          announce("Email subject and body copied to clipboard.");
          return;
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard
            .writeText(fullText)
            .then(() => announce("Email subject and body copied to clipboard."))
            .catch(() => announce("Copy failed. Please copy the text manually."));
        }
      });
    }
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", initAdjustmentsBuilder);
    } else {
      initAdjustmentsBuilder();
    }
  }

  const exported = {
    composeAdjustmentEmail: composeAdjustmentEmail,
    cleanText: cleanText,
  };

  if (typeof window !== "undefined") {
    window.ReasonableAdjustmentsBuilder = exported;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = exported;
  }
})();
