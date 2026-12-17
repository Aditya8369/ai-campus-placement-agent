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

  function updateSummaryCounter(summary) {
    if (!summary) return;
    var badge = document.getElementById("puzzleSolvedSummaryBadge");
    if (badge) {
      badge.textContent = summary.solved_count + "/" + summary.total_puzzles + " solved";
    }
  }

  function initPuzzleHandlers() {
    // Progressive Hints
    document.querySelectorAll(".btn-puzzle-hint").forEach(function (btn) {
      btn.addEventListener("click", async function () {
        var puzzleId = this.getAttribute("data-puzzle-id");
        var nextIdx = parseInt(this.getAttribute("data-next-hint") || "0", 10);
        var headers = { "Content-Type": "application/json" };
        var csrfToken = getCsrfToken();
        if (csrfToken) headers["X-CSRFToken"] = csrfToken;

        this.disabled = true;
        try {
          var res = await fetch("/api/interview-puzzles/" + encodeURIComponent(puzzleId) + "/hint", {
            method: "POST",
            headers: headers,
            body: JSON.stringify({ hint_index: nextIdx }),
          });
          var data = await res.json();
          if (data && data.success) {
            var listEl = document.getElementById("puzzleHintsList-" + puzzleId);
            if (listEl && Array.isArray(data.revealed_hints)) {
              listEl.innerHTML = data.revealed_hints
                .map(function (h, i) {
                  return (
                    '<div class="alert alert-warning py-2 px-3 small mb-1"><strong>Hint ' +
                    (i + 1) +
                    ":</strong> " +
                    escapeHtml(h) +
                    "</div>"
                  );
                })
                .join("");
              listEl.classList.remove("d-none");
            }
            if (data.has_more_hints) {
              this.setAttribute("data-next-hint", String(data.hints_revealed));
              this.textContent = "Show Hint (" + (data.hints_revealed + 1) + "/" + data.total_hints + ")";
              this.disabled = false;
            } else {
              this.textContent = "All Hints Shown (" + data.total_hints + "/" + data.total_hints + ")";
            }
          } else {
            this.disabled = false;
          }
        } catch (err) {
          this.disabled = false;
        }
      });
    });

    // Reveal Solution after Attempt
    document.querySelectorAll(".btn-reveal-solution").forEach(function (btn) {
      btn.addEventListener("click", async function () {
        var puzzleId = this.getAttribute("data-puzzle-id");
        var attemptEl = document.getElementById("puzzleAttempt-" + puzzleId);
        var attemptText = attemptEl ? attemptEl.value.trim() : "";
        var headers = { "Content-Type": "application/json" };
        var csrfToken = getCsrfToken();
        if (csrfToken) headers["X-CSRFToken"] = csrfToken;

        this.disabled = true;
        try {
          var res = await fetch("/api/interview-puzzles/" + encodeURIComponent(puzzleId) + "/reveal", {
            method: "POST",
            headers: headers,
            body: JSON.stringify({ attempt: attemptText, reveal: true }),
          });
          var data = await res.json();
          if (data && data.success && data.solution) {
            var solBox = document.getElementById("puzzleSolutionBox-" + puzzleId);
            if (solBox) {
              solBox.innerHTML =
                '<div class="alert alert-success rounded-3 mb-0 small">' +
                '<div class="fw-bold mb-1">Answer: ' +
                escapeHtml(data.solution.short_answer) +
                "</div>" +
                "<div>" +
                escapeHtml(data.solution.explanation) +
                "</div></div>";
              solBox.classList.remove("d-none");
            }
            this.textContent = "Solution Revealed";
          } else {
            this.disabled = false;
          }
        } catch (err) {
          this.disabled = false;
        }
      });
    });

    // Toggle Solved Status
    document.querySelectorAll(".btn-toggle-puzzle-solved").forEach(function (btn) {
      btn.addEventListener("click", async function () {
        var puzzleId = this.getAttribute("data-puzzle-id");
        var currentlySolved = this.getAttribute("data-solved") === "true";
        var nextSolved = !currentlySolved;
        var headers = { "Content-Type": "application/json" };
        var csrfToken = getCsrfToken();
        if (csrfToken) headers["X-CSRFToken"] = csrfToken;

        this.disabled = true;
        try {
          var res = await fetch("/api/interview-puzzles/" + encodeURIComponent(puzzleId) + "/solved", {
            method: "POST",
            headers: headers,
            body: JSON.stringify({ solved: nextSolved }),
          });
          var data = await res.json();
          if (data && data.success) {
            var active = !!data.solved;
            this.setAttribute("data-solved", active ? "true" : "false");
            this.className = active
              ? "btn btn-success btn-sm rounded-pill btn-toggle-puzzle-solved"
              : "btn btn-outline-success btn-sm rounded-pill btn-toggle-puzzle-solved";
            this.textContent = active ? "Solved ✓" : "Mark as Solved";
            updateSummaryCounter(data.summary);
          }
        } finally {
          this.disabled = false;
        }
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initPuzzleHandlers);
  } else {
    initPuzzleHandlers();
  }
})();
