(function () {
  "use strict";

  function initProfileSkillEndorsements() {
    if (typeof document === "undefined") {
      return;
    }

    const section = document.getElementById("skillEndorsementsSection");
    if (!section) {
      return;
    }

    const csrfMeta = document.querySelector("meta[name=\"csrf-token\"]");
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";
    const skillsInput = document.getElementById("endorseTargetSkillsInput");
    const relHintSelect = document.getElementById("endorseRelationshipHint");
    const btnCreateLink = document.getElementById("btnCreateEndorseLink");
    const linkResultBox = document.getElementById("endorseLinkResultBox");
    const newUrlInput = document.getElementById("endorseGeneratedUrlInput");
    const btnCopyNewUrl = document.getElementById("btnCopyEndorseUrl");
    const statusFeedback = document.getElementById("endorseActionFeedback");

    function showFeedback(msg, isError) {
      if (!statusFeedback) {
        return;
      }
      statusFeedback.textContent = msg;
      statusFeedback.className = isError ? "small text-danger mt-2" : "small text-success mt-2";
    }

    async function postJson(url, payload) {
      const res = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        body: JSON.stringify(payload || {}),
      });
      return res;
    }

    if (btnCreateLink && skillsInput) {
      btnCreateLink.addEventListener("click", async () => {
        const rawSkills = (skillsInput.value || "").trim();
        if (!rawSkills) {
          showFeedback("Enter at least one skill (comma-separated).", true);
          return;
        }
        btnCreateLink.disabled = true;
        try {
          const res = await postJson("/api/skill-endorsements/links", {
            skills: rawSkills,
            relationship_hint: relHintSelect ? relHintSelect.value : "",
          });
          const data = await res.json();
          if (res.ok && data.success && data.link) {
            const fullUrl = window.location.origin + data.link.endorse_path;
            if (newUrlInput && linkResultBox) {
              newUrlInput.value = fullUrl;
              linkResultBox.classList.remove("d-none");
            }
            showFeedback("Invite link created! Share it with a teacher or peer.", false);
            setTimeout(() => window.location.reload(), 900);
          } else {
            showFeedback(data.error || "Failed to create invite link.", true);
          }
        } catch (err) {
          showFeedback("Network error creating invite link.", true);
        } finally {
          btnCreateLink.disabled = false;
        }
      });
    }

    if (btnCopyNewUrl && newUrlInput) {
      btnCopyNewUrl.addEventListener("click", () => {
        if (!newUrlInput.value) {
          return;
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard
            .writeText(newUrlInput.value)
            .then(() => showFeedback("Endorsement link copied to clipboard.", false))
            .catch(() => showFeedback("Copy failed; select link manually.", true));
        }
      });
    }

    Array.from(document.querySelectorAll(".btn-revoke-endorse-link")).forEach((btn) => {
      btn.addEventListener("click", async () => {
        const linkId = btn.dataset.linkId;
        if (!linkId) {
          return;
        }
        const res = await postJson(`/api/skill-endorsements/links/${linkId}/revoke`, {});
        if (res.ok) {
          window.location.reload();
        }
      });
    });

    Array.from(document.querySelectorAll(".btn-endorsement-action")).forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.endorsementId;
        const action = btn.dataset.action;
        if (!id || !action) {
          return;
        }
        const res = await postJson(`/api/skill-endorsements/${id}/${action}`, {});
        if (res.ok) {
          window.location.reload();
        }
      });
    });
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", initProfileSkillEndorsements);
    } else {
      initProfileSkillEndorsements();
    }
  }
})();
