(function () {
  "use strict";

  function escapeTextHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeHttpUrl(rawUrl) {
    const clean = String(rawUrl || "").trim();
    if (/^https:\/\//i.test(clean)) {
      return clean;
    }
    return "#";
  }

  function filterDirectoryEntries(entries, filters) {
    const f = filters || {};
    const year = String(f.year || "all").trim();
    const genderFocus = String(f.genderFocus || "all").trim().toLowerCase();
    const branch = String(f.branch || "all").trim();
    const maxDays = typeof f.maxDays === "number" ? f.maxDays : null;
    const includeExpired = Boolean(f.includeExpired);
    const bookmarkedOnly = Boolean(f.bookmarkedOnly);
    const query = String(f.search || "").trim().toLowerCase();

    return (entries || []).filter((item) => {
      if (item.is_expired && !includeExpired) {
        return false;
      }
      if (year.toLowerCase() !== "all" && !(item.eligible_years || []).includes(year)) {
        return false;
      }
      if (
        genderFocus !== "all" &&
        String(item.gender_focus || "all").toLowerCase() !== genderFocus
      ) {
        return false;
      }
      if (branch.toLowerCase() !== "all") {
        const branches = item.branches || [];
        if (!branches.includes(branch) && !branches.includes("All Branches")) {
          return false;
        }
      }
      if (maxDays !== null) {
        const rem = item.days_remaining;
        if (typeof rem !== "number" || rem < 0 || rem > maxDays) {
          return false;
        }
      }
      if (bookmarkedOnly && !item.is_bookmarked) {
        return false;
      }
      if (query) {
        const hay = [item.name, item.provider, item.eligibility, item.benefits]
          .map((s) => String(s || "").toLowerCase())
          .join(" ");
        if (!hay.includes(query)) {
          return false;
        }
      }
      return true;
    });
  }

  function windowKeyToDays(key) {
    if (key === "within_14_days") {
      return 14;
    }
    if (key === "within_30_days") {
      return 30;
    }
    if (key === "within_90_days") {
      return 90;
    }
    return null;
  }

  function initFundingDirectory() {
    if (typeof document === "undefined") {
      return;
    }

    const dataEl = document.getElementById("dirProgrammesDataJson");
    const grid = document.getElementById("dirProgrammesGrid");
    if (!dataEl || !grid) {
      return;
    }

    let entries = [];
    try {
      entries = JSON.parse(dataEl.textContent || "[]");
    } catch (e) {
      entries = [];
    }

    const yearSelect = document.getElementById("dirFilterYear");
    const genderSelect = document.getElementById("dirFilterGender");
    const branchSelect = document.getElementById("dirFilterBranch");
    const deadlineSelect = document.getElementById("dirFilterDeadline");
    const searchInput = document.getElementById("dirSearchInput");
    const bookmarkedCheck = document.getElementById("dirBookmarkedOnly");
    const expiredCheck = document.getElementById("dirIncludeExpired");
    const visibleCountEl = document.getElementById("dirVisibleCount");
    const bookmarkedCountEl = document.getElementById("dirBookmarkedCount");
    const liveRegion = document.getElementById("dirLiveRegion");
    const csrfMeta = document.querySelector("meta[name=\"csrf-token\"]");
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

    function announce(msg) {
      if (liveRegion) {
        liveRegion.textContent = msg;
      }
    }

    function updateBookmarkCounter() {
      if (bookmarkedCountEl) {
        const count = entries.filter((item) => item.is_bookmarked).length;
        bookmarkedCountEl.textContent = String(count);
      }
    }

    function renderGrid() {
      const visible = filterDirectoryEntries(entries, {
        year: yearSelect ? yearSelect.value : "all",
        genderFocus: genderSelect ? genderSelect.value : "all",
        branch: branchSelect ? branchSelect.value : "all",
        maxDays: windowKeyToDays(deadlineSelect ? deadlineSelect.value : "all"),
        includeExpired: expiredCheck ? expiredCheck.checked : false,
        bookmarkedOnly: bookmarkedCheck ? bookmarkedCheck.checked : false,
        search: searchInput ? searchInput.value : "",
      });

      if (visibleCountEl) {
        visibleCountEl.textContent = String(visible.length);
      }

      if (visible.length === 0) {
        grid.innerHTML =
          "<div class=\"col-12\"><div class=\"alert alert-secondary rounded-4\">" +
          "No programmes match these combined filters.</div></div>";
        return;
      }

      grid.innerHTML = visible
        .map((p) => {
          const safeId = escapeTextHtml(p.id);
          const url = safeHttpUrl(p.official_url);
          const dueBadge = p.is_expired
            ? "<span class=\"badge bg-secondary-subtle text-secondary border rounded-pill\">" +
              "Expired</span>"
            : `<span class="badge bg-info-subtle text-info-emphasis border ` +
              `border-info-subtle rounded-pill">Deadline: ${escapeTextHtml(p.deadline)}</span>`;
          const genderTag =
            p.gender_focus === "women_non_binary"
              ? "<span class=\"badge bg-primary-subtle text-primary border " +
                "border-primary-subtle rounded-pill\">Women / Underrepresented</span>"
              : "";
          const bmClass = p.is_bookmarked ? "btn-warning" : "btn-outline-secondary";
          const bmLabel = p.is_bookmarked ? "Bookmarked" : "Bookmark";
          const trackerBtn = p.in_tracker
            ? "<button type=\"button\" class=\"btn btn-success btn-sm rounded-pill px-3\" " +
              "disabled>In Tracker</button>"
            : `<button type="button" class="btn btn-outline-primary btn-sm rounded-pill px-3 ` +
              `btn-dir-track" data-prog-id="${safeId}">Add Deadline to Tracker</button>`;

          return (
            "<div class=\"col-md-6\">" +
            "<article class=\"card h-100 border-0 shadow-sm rounded-4 p-3 p-md-4\">" +
            "<div class=\"d-flex flex-wrap justify-content-between align-items-start " +
            "gap-2 mb-2\">" +
            "<div>" +
            `<div class="small fw-semibold text-primary">${escapeTextHtml(p.provider)} ` +
            `&bull; ${escapeTextHtml(p.programme_type)}</div>` +
            `<h3 class="h5 fw-bold mb-0">${escapeTextHtml(p.name)}</h3>` +
            "</div>" +
            `<div class="d-flex flex-wrap gap-1">${dueBadge}${genderTag}</div>` +
            "</div>" +
            `<p class="small text-dark mb-1"><strong>Eligibility:</strong> ` +
            `${escapeTextHtml(p.eligibility)}</p>` +
            `<p class="small text-secondary mb-2"><strong>Benefits:</strong> ` +
            `${escapeTextHtml(p.benefits)}</p>` +
            `<div class="small text-muted mb-3"><strong>Years:</strong> ` +
            `${escapeTextHtml((p.eligible_years || []).join(", "))} &bull; ` +
            `<strong>Branches:</strong> ${escapeTextHtml((p.branches || []).join(", "))}</div>` +
            "<div class=\"mt-auto pt-2 border-top d-flex flex-wrap justify-content-between " +
            "align-items-center gap-2\">" +
            `<a href="${escapeTextHtml(url)}" target="_blank" rel="noopener noreferrer" ` +
            "class=\"small fw-semibold\">Official Source</a>" +
            "<div class=\"d-flex flex-wrap gap-2\">" +
            `<button type="button" class="btn ${bmClass} btn-sm rounded-pill px-3 ` +
            `btn-dir-bookmark" data-prog-id="${safeId}">${bmLabel}</button>` +
            trackerBtn +
            "</div></div></article></div>"
          );
        })
        .join("");

      Array.from(grid.querySelectorAll(".btn-dir-bookmark")).forEach((btn) => {
        btn.addEventListener("click", () => handleBookmark(btn.dataset.progId));
      });
      Array.from(grid.querySelectorAll(".btn-dir-track")).forEach((btn) => {
        btn.addEventListener("click", () => handleAddToTracker(btn.dataset.progId));
      });
    }

    async function handleBookmark(progId) {
      if (!progId) {
        return;
      }
      try {
        const res = await fetch(
          `/api/funding-programmes/${encodeURIComponent(progId)}/bookmark`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
          }
        );
        const data = await res.json();
        if (data.success) {
          entries.forEach((item) => {
            if (item.id === progId) {
              item.is_bookmarked = Boolean(data.is_bookmarked);
            }
          });
          updateBookmarkCounter();
          renderGrid();
          announce(
            data.is_bookmarked ? "Programme bookmarked." : "Removed programme bookmark."
          );
        }
      } catch (e) {
        announce("Could not update bookmark.");
      }
    }

    async function handleAddToTracker(progId) {
      if (!progId) {
        return;
      }
      try {
        const res = await fetch(
          `/api/funding-programmes/${encodeURIComponent(progId)}/add-to-tracker`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
          }
        );
        const data = await res.json();
        if (data.success) {
          entries.forEach((item) => {
            if (item.id === progId) {
              item.in_tracker = true;
            }
          });
          renderGrid();
          announce("Programme deadline added to your application tracker.");
        }
      } catch (e) {
        announce("Could not add deadline to tracker.");
      }
    }

    async function refreshFromServer() {
      const includeExp = expiredCheck && expiredCheck.checked ? "true" : "false";
      try {
        const res = await fetch(`/api/funding-programmes?include_expired=${includeExp}`);
        const data = await res.json();
        if (data.success && Array.isArray(data.programmes)) {
          entries = data.programmes;
          updateBookmarkCounter();
        }
      } catch (e) {
        // Keep current in-memory list cleanly on offline error
      }
      renderGrid();
    }

    [yearSelect, genderSelect, branchSelect, deadlineSelect, bookmarkedCheck].forEach((el) => {
      if (el) {
        el.addEventListener("change", renderGrid);
      }
    });
    if (searchInput) {
      searchInput.addEventListener("input", renderGrid);
    }
    if (expiredCheck) {
      expiredCheck.addEventListener("change", refreshFromServer);
    }

    renderGrid();
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", initFundingDirectory);
    } else {
      initFundingDirectory();
    }
  }

  const exported = {
    filterDirectoryEntries: filterDirectoryEntries,
    windowKeyToDays: windowKeyToDays,
    safeHttpUrl: safeHttpUrl,
  };

  if (typeof window !== "undefined") {
    window.FundingMentorshipDirectory = exported;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = exported;
  }
})();
