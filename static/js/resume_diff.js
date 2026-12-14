document.addEventListener("DOMContentLoaded", () => {
    const saveForm = document.getElementById("saveResumeVersionForm");
    const baseSelect = document.getElementById("selectBaseRevision");
    const targetSelect = document.getElementById("selectTargetRevision");
    const compareBtn = document.getElementById("btnRunVersionCompare");
    const alertBanner = document.getElementById("diffAlertBanner");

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

    function renderComparison(comp) {
        if (!comp) return;
        const m = comp.metrics || {};

        const scoreEl = document.getElementById("metricScoreDelta");
        if (scoreEl) {
            scoreEl.textContent = `${m.score_delta_formatted} pts`;
            scoreEl.className = `h4 fw-bold mb-0 ${m.score_delta > 0 ? "text-success" : m.score_delta < 0 ? "text-danger" : ""
                }`;
        }

        const wordEl = document.getElementById("metricWordDelta");
        if (wordEl) {
            wordEl.textContent = `${m.word_count_delta_formatted} words`;
        }

        const linesEl = document.getElementById("metricLinesDelta");
        if (linesEl) {
            linesEl.innerHTML = `<span class="text-success">+${m.added_lines}</span> / <span class="text-danger">-${m.removed_lines}</span>`;
        }

        const gained = m.gained_keywords || [];
        const lost = m.lost_keywords || [];
        const shared = m.shared_keywords || [];
        const gainedCountEl = document.getElementById("metricGainedKwCount");
        if (gainedCountEl) gainedCountEl.textContent = String(gained.length);

        const winnerBanner = document.getElementById("betterVersionBanner");
        if (winnerBanner) {
            winnerBanner.classList.remove("d-none");
            if (m.winner === "tie") {
                winnerBanner.innerHTML = `<strong>Higher Scoring Version:</strong> Tie (${comp.base_version.ats_score}% overall)`;
            } else {
                winnerBanner.innerHTML = `<strong>Higher Scoring Version:</strong> ${escapeHtml(m.higher_scoring_version_label)} (${escapeHtml(m.score_delta_formatted)} pts vs base)`;
            }
        }

        const pillsBox = document.getElementById("gainedKeywordsPills");
        if (pillsBox) {
            pillsBox.innerHTML = gained.length
                ? gained.map((kw) => `<span class="badge bg-success">+ ${escapeHtml(kw)}</span>`).join(" ")
                : '<span class="small text-muted">No new technical keywords added between these revisions.</span>';
        }

        const extraKwBar = document.getElementById("lostAndSharedKeywordsBar");
        if (extraKwBar) {
            const sharedHtml = shared.map((kw) => `<span class="badge bg-secondary-subtle text-secondary border">= ${escapeHtml(kw)}</span>`).join(" ");
            const lostHtml = lost.map((kw) => `<span class="badge bg-danger">- ${escapeHtml(kw)}</span>`).join(" ");
            extraKwBar.innerHTML = [sharedHtml, lostHtml].filter(Boolean).join(" ");
        }

        const secBody = document.getElementById("sectionScoresTableBody");
        if (secBody) {
            const secRows = comp.section_comparison || [];
            secBody.innerHTML = secRows.length
                ? secRows.map((s) => `
                    <tr>
                      <td class="fw-semibold">${escapeHtml(s.label)}</td>
                      <td class="text-center">${s.base_score}</td>
                      <td class="text-center">${s.target_score}</td>
                      <td class="text-center ${s.delta > 0 ? "text-success" : s.delta < 0 ? "text-danger" : ""}">${escapeHtml(s.delta_formatted)}</td>
                      <td class="text-center">${escapeHtml(s.better)}</td>
                    </tr>`).join("")
                : '<tr><td colspan="5" class="text-center text-muted small py-2">No section scores available.</td></tr>';
        }

        const baseHdr = document.getElementById("splitBaseHeader");
        const targetHdr = document.getElementById("splitTargetHeader");
        if (baseHdr) {
            baseHdr.textContent = `${comp.base_version.version_label} (${comp.base_version.ats_score}% | ${comp.base_version.word_count}w)`;
        }
        if (targetHdr) {
            targetHdr.textContent = `${comp.target_version.version_label} (${comp.target_version.ats_score}% | ${comp.target_version.word_count}w)`;
        }

        const tbody = document.getElementById("splitDiffTableBody");
        if (tbody) {
            const rows = comp.split_diff_rows || [];
            tbody.innerHTML = rows
                .map((row) => {
                    const leftCls =
                        row.type === "removed" || row.type === "modified" ? "diff-cell-removed" : "";
                    const rightCls =
                        row.type === "added" || row.type === "modified" ? "diff-cell-added" : "";
                    return `
            <tr>
              <td class="diff-line-num ${leftCls}">${row.base_line_num || ""}</td>
              <td class="${leftCls}" style="white-space: pre-wrap;">${escapeHtml(row.base_text)}</td>
              <td class="diff-line-num border-start ${rightCls}">${row.target_line_num || ""}</td>
              <td class="${rightCls}" style="white-space: pre-wrap;">${escapeHtml(row.target_text)}</td>
            </tr>`;
                })
                .join("");
        }
    }

    function renderSavedVersionsList(versions, maxVersions) {
        const badge = document.getElementById("versionLimitBadge");
        if (badge && maxVersions) {
            badge.textContent = `${versions.length} / ${maxVersions} versions saved`;
        }
        const listEl = document.getElementById("savedVersionsList");
        if (!listEl) return;
        if (!versions.length) {
            listEl.innerHTML = '<li class="list-group-item text-muted small py-3 text-center">No saved versions yet.</li>';
            return;
        }
        listEl.innerHTML = versions.map((v) => `
          <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" data-version-id="${escapeHtml(v.id)}">
            <div>
              <strong class="version-label-text">${escapeHtml(v.version_label)}</strong>
              <div class="small text-muted">Overall: ${v.ats_score}% &bull; ${v.keyword_count} keywords &bull; ${v.word_count} words</div>
            </div>
            <div class="btn-group btn-group-sm">
              <button type="button" class="btn btn-outline-primary btn-rename-version" data-id="${escapeHtml(v.id)}" data-label="${escapeHtml(v.version_label)}">Rename</button>
              <button type="button" class="btn btn-outline-danger btn-delete-version" data-id="${escapeHtml(v.id)}" data-label="${escapeHtml(v.version_label)}">Delete</button>
            </div>
          </li>`).join("");
    }

    async function refreshVersionDropdowns(selectBaseId, selectTargetId) {
        const resp = await fetch("/api/resume-versions");
        const data = await resp.json();
        if (!resp.ok || !data.success) return;

        const versions = data.versions || [];
        renderSavedVersionsList(versions, data.max_versions);
        [baseSelect, targetSelect].forEach((sel) => {
            if (!sel) return;
            sel.innerHTML = versions
                .map(
                    (v) =>
                        `<option value="${escapeHtml(v.id)}">${escapeHtml(v.version_label)} (${v.ats_score}%)</option>`
                )
                .join("");
        });

        if (versions.length >= 2) {
            baseSelect.value = selectBaseId || versions[versions.length - 2].id;
            targetSelect.value = selectTargetId || versions[versions.length - 1].id;
            await runComparison();
        } else if (versions.length === 1) {
            baseSelect.value = versions[0].id;
            targetSelect.value = versions[0].id;
            await runComparison();
        }
    }

    const savedList = document.getElementById("savedVersionsList");
    if (savedList) {
        savedList.addEventListener("click", async (e) => {
            const renameBtn = e.target.closest(".btn-rename-version");
            if (renameBtn) {
                const id = renameBtn.getAttribute("data-id");
                const current = renameBtn.getAttribute("data-label") || "";
                const nextLabel = window.prompt("Enter new name for this resume version:", current);
                if (!nextLabel || !nextLabel.trim()) return;
                const resp = await fetch(`/api/resume-versions/${encodeURIComponent(id)}`, {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify({ version_label: nextLabel.trim() }),
                });
                const data = await resp.json();
                if (!resp.ok || !data.success) {
                    showBanner("danger", data.message || "Could not rename resume version.");
                    return;
                }
                showBanner("success", `Renamed version to "${data.version.version_label}".`);
                await refreshVersionDropdowns(baseSelect ? baseSelect.value : undefined, targetSelect ? targetSelect.value : undefined);
                return;
            }

            const deleteBtn = e.target.closest(".btn-delete-version");
            if (deleteBtn) {
                const id = deleteBtn.getAttribute("data-id");
                const resp = await fetch(`/api/resume-versions/${encodeURIComponent(id)}`, {
                    method: "DELETE",
                    headers: {
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                });
                const data = await resp.json();
                if (!resp.ok || !data.success) {
                    showBanner("danger", data.message || "Could not delete resume version.");
                    return;
                }
                showBanner("success", "Deleted resume version.");
                await refreshVersionDropdowns();
            }
        });
    }

    async function runComparison() {
        if (!baseSelect || !targetSelect || !baseSelect.value || !targetSelect.value) return;
        const resp = await fetch("/api/resume-versions/compare", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify({
                base_version_id: baseSelect.value,
                target_version_id: targetSelect.value,
            }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not compare selected revisions.");
            return;
        }
        if (alertBanner) alertBanner.classList.add("d-none");
        renderComparison(data.comparison);
    }

    if (saveForm) {
        saveForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const formData = new FormData(saveForm);
            const payload = Object.fromEntries(formData.entries());

            const resp = await fetch("/api/resume-versions", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not save resume revision.");
                return;
            }

            const prevTarget = targetSelect ? targetSelect.value : "";
            saveForm.reset();
            showBanner("success", `Saved revision "${data.version.version_label}" (Score: ${data.version.ats_score}%).`);
            await refreshVersionDropdowns(prevTarget || undefined, data.version.id);
        });
    }

    if (compareBtn) {
        compareBtn.addEventListener("click", runComparison);
    }
});
