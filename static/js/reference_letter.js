(function () {
  "use strict";

  function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function copyTextToClipboard(text, callback) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard
        .writeText(text)
        .then(function () {
          callback(true);
        })
        .catch(function () {
          callback(fallbackCopy(text));
        });
      return;
    }
    callback(fallbackCopy(text));
  }

  function fallbackCopy(text) {
    var helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.appendChild(helper);
    helper.select();
    var ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (e) {
      ok = false;
    }
    document.body.removeChild(helper);
    return ok;
  }

  function updateContextPromptHints() {
    var selectEl = document.getElementById("refRecipientType");
    var contextLabel = document.getElementById("refContextLabel");
    var contextInput = document.getElementById("refContextDetail");
    if (!selectEl) return;
    var selectedOpt = selectEl.options[selectEl.selectedIndex];
    if (!selectedOpt) return;
    var labelText = selectedOpt.getAttribute("data-context-label");
    var placeholderText = selectedOpt.getAttribute("data-context-placeholder");
    if (contextLabel && labelText) contextLabel.textContent = labelText;
    if (contextInput && placeholderText) contextInput.placeholder = placeholderText;
  }

  function initReferenceLetterHelper() {
    var recipientSelect = document.getElementById("refRecipientType");
    if (recipientSelect) {
      recipientSelect.addEventListener("change", updateContextPromptHints);
      updateContextPromptHints();
    }

    var form = document.getElementById("referenceLetterForm");
    if (form) {
      form.addEventListener("submit", async function (event) {
        event.preventDefault();
        var statusEl = document.getElementById("refComposeStatus");
        var generateBtn = document.getElementById("btnGenerateRefDraft");

        var payload = {
          recipient_type: recipientSelect ? recipientSelect.value : "professor",
          purpose: (document.getElementById("refPurpose") || {}).value || "job",
          student_name: ((document.getElementById("refStudentName") || {}).value || "").trim(),
          recipient_name: ((document.getElementById("refRecipientName") || {}).value || "").trim(),
          target_role: ((document.getElementById("refTargetRole") || {}).value || "").trim(),
          deadline: ((document.getElementById("refDeadlineInput") || {}).value || "").trim(),
          context_detail: ((document.getElementById("refContextDetail") || {}).value || "").trim(),
        };

        var headers = { "Content-Type": "application/json" };
        var csrfToken = getCsrfToken();
        if (csrfToken) headers["X-CSRFToken"] = csrfToken;

        if (generateBtn) generateBtn.disabled = true;
        if (statusEl) statusEl.textContent = "Generating draft...";

        try {
          var res = await fetch("/api/reference-letter/compose", {
            method: "POST",
            headers: headers,
            body: JSON.stringify(payload),
          });
          var data = await res.json();
          if (data && data.success && data.draft) {
            var subjEl = document.getElementById("refDraftSubject");
            var bodyEl = document.getElementById("refDraftBody");
            if (subjEl) subjEl.value = data.draft.subject || "";
            if (bodyEl) bodyEl.value = data.draft.body || "";
            if (statusEl) statusEl.textContent = "Draft ready. Edit anything below and copy when ready.";
          } else if (statusEl) {
            statusEl.textContent = (data && data.error) || "Please fill in all required fields.";
          }
        } catch (err) {
          if (statusEl) statusEl.textContent = "Network error generating draft.";
        } finally {
          if (generateBtn) generateBtn.disabled = false;
        }
      });
    }

    var copyBtn = document.getElementById("btnCopyReferenceDraft");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var subj = ((document.getElementById("refDraftSubject") || {}).value || "").trim();
        var body = ((document.getElementById("refDraftBody") || {}).value || "").trim();
        if (!subj && !body) return;
        var fullText = subj ? "Subject: " + subj + "\n\n" + body : body;
        var feedbackEl = document.getElementById("refCopyFeedback");
        copyTextToClipboard(fullText, function (ok) {
          if (feedbackEl) {
            feedbackEl.textContent = ok
              ? "Copied subject and draft email to clipboard!"
              : "Copy blocked by browser; please select and copy the text manually.";
          }
        });
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initReferenceLetterHelper);
  } else {
    initReferenceLetterHelper();
  }
})();
