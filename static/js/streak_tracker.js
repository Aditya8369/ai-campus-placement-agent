document.addEventListener("DOMContentLoaded", () => {
    const checkinForm = document.getElementById("dailyCheckinForm");
    const goalsForm = document.getElementById("weeklyGoalsForm");
    const alertBanner = document.getElementById("streakAlertBanner");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function escapeHtml(val) {
        const div = document.createElement("div");
        div.textContent = val == null ? "" : String(val);
        return div.innerHTML;
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function renderDigest(digest) {
        if (!digest) return;

        if (digest.streaks) {
            document.getElementById("statCurrentStreak").textContent = `${digest.streaks.current_streak_days}d`;
            document.getElementById("statLongestStreak").textContent = `${digest.streaks.longest_streak_days}d`;
        }
        document.getElementById("statWeeklyOverallPct").textContent = `${digest.overall_weekly_completion_pct}%`;

        const heatmapGrid = document.getElementById("activityHeatmapGrid");
        if (heatmapGrid && Array.isArray(digest.heatmap_days)) {
            heatmapGrid.innerHTML = digest.heatmap_days
                .map(
                    (day) => `
          <div
            class="heatmap-cell heatmap-level-${day.level}"
            title="${escapeHtml(day.date)} (${escapeHtml(day.weekday)}): ${day.count} activity item(s), ${day.minutes} check-in mins">
          </div>`
                )
                .join("");
        }

        (digest.weekly_progress_bars || []).forEach((bar) => {
            const wrapper = document.querySelector(`[data-goal-key="${bar.key}"]`);
            if (!wrapper) return;
            const ratioEl = wrapper.querySelector(".goal-ratio-text");
            const barEl = wrapper.querySelector(".progress-bar");
            if (ratioEl) {
                ratioEl.textContent = `${bar.completed} / ${bar.target} (${bar.completion_pct}%)`;
            }
            if (barEl) {
                barEl.style.width = `${bar.completion_pct}%`;
                barEl.className = `progress-bar ${bar.is_met ? "bg-success" : "bg-primary"}`;
            }
        });

        const recentList = document.getElementById("recentCheckinsList");
        if (recentList && Array.isArray(digest.recent_checkins)) {
            if (!digest.recent_checkins.length) {
                recentList.innerHTML = '<li class="list-group-item px-0 text-muted">No daily check-ins recorded yet.</li>';
            } else {
                recentList.innerHTML = digest.recent_checkins
                    .map(
                        (item) => `
            <li class="list-group-item px-0">
              <strong>${escapeHtml(item.checkin_date)}</strong> • ${escapeHtml(item.category_label)} (${item.minutes_spent} mins)
              ${item.note ? `<div class="text-muted">${escapeHtml(item.note)}</div>` : ""}
            </li>`
                    )
                    .join("");
            }
        }
    }

    if (checkinForm) {
        checkinForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(checkinForm);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/streak/checkin", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not record check-in.");
                return;
            }

            document.getElementById("checkinNote").value = "";
            showBanner("success", "Daily preparation check-in logged! Streak and weekly goals updated.");
            renderDigest(data);
        });
    }

    if (goalsForm) {
        goalsForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(goalsForm);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/streak/goals", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not update weekly goals.");
                return;
            }

            showBanner("success", "Weekly target goals updated.");
            renderDigest(data);
        });
    }
});
