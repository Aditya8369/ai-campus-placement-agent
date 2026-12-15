(function () {
  "use strict";

  function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function updateProgressBadges(state) {
    if (!state || !Array.isArray(state.routes)) return;
    state.routes.forEach(function (route) {
      var badge = document.querySelector('[data-route-progress="' + route.id + '"]');
      if (badge) {
        badge.textContent = route.completed_count + "/" + route.total_count + " completed";
      }
    });
    if (state.summary) {
      var overallBadge = document.getElementById("psOverallProgressBadge");
      if (overallBadge) {
        overallBadge.textContent =
          state.summary.completed_count + "/" + state.summary.total_count + " completed";
      }
    }
  }

  function initChecklists() {
    var checkboxes = document.querySelectorAll(".ps-checklist-checkbox");
    checkboxes.forEach(function (checkbox) {
      checkbox.addEventListener("change", async function () {
        var itemId = this.getAttribute("data-item-id");
        var completed = !!this.checked;
        var csrfToken = getCsrfToken();
        var headers = { "Content-Type": "application/json" };
        if (csrfToken) headers["X-CSRFToken"] = csrfToken;

        this.disabled = true;
        try {
          var res = await fetch("/api/public-sector-routes/checklist", {
            method: "POST",
            headers: headers,
            body: JSON.stringify({ item_id: itemId, completed: completed }),
          });
          var data = await res.json();
          if (data && data.success && data.state) {
            updateProgressBadges(data.state);
          } else {
            this.checked = !completed;
          }
        } catch (err) {
          this.checked = !completed;
        } finally {
          this.disabled = false;
        }
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initChecklists);
  } else {
    initChecklists();
  }
})();
