document.addEventListener("DOMContentLoaded", () => {
    const criteriaDataEl = document.getElementById("offerMatrixCriteriaData");
    const criteriaList = criteriaDataEl ? JSON.parse(criteriaDataEl.textContent) : [];
    const MAX_OFFERS = 4;

    const headerRow = document.getElementById("offerHeaderRow");
    const criteriaBody = document.getElementById("offerCriteriaBody");
    const totalsRow = document.getElementById("offerTotalsRow");
    const addOfferBtn = document.getElementById("btnAddOfferColumn");
    const exportMdBtn = document.getElementById("btnExportMatrixMarkdown");
    const exportJsonBtn = document.getElementById("btnExportMatrixJson");
    const alertBanner = document.getElementById("matrixAlertBanner");

    let offersState = [
        {
            offer_id: "offer-1",
            company: "Google",
            role: "SDE-1",
            scores: {
                role_alignment: 9,
                tech_stack_growth: 9,
                compensation_stability: 9,
                location_cost: 7,
                mentorship_culture: 9,
                ppo_brand_value: 10,
            },
        },
        {
            offer_id: "offer-2",
            company: "Startup (Series B)",
            role: "Full-Stack Engineer",
            scores: {
                role_alignment: 9,
                tech_stack_growth: 8,
                compensation_stability: 7,
                location_cost: 8,
                mentorship_culture: 8,
                ppo_brand_value: 7,
            },
        },
    ];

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

    function getWeightsMap() {
        const weights = {};
        document.querySelectorAll(".criterion-weight-input").forEach((inp) => {
            const cid = inp.dataset.criterionId;
            let val = parseInt(inp.value || "3", 10);
            if (Number.isNaN(val) || val < 1) val = 1;
            if (val > 5) val = 5;
            weights[cid] = val;
        });
        return weights;
    }

    function renderMatrixColumns() {
        // Clear existing dynamic offer columns
        document.querySelectorAll(".dynamic-offer-col").forEach((el) => el.remove());

        offersState.forEach((offer, idx) => {
            // 1. Header Cell
            const th = document.createElement("th");
            th.className = "dynamic-offer-col";
            th.style.minWidth = "190px";
            th.innerHTML = `
        <div class="d-flex justify-content-between align-items-center mb-1">
          <span class="badge bg-secondary">Offer #${idx + 1}</span>
          <button
            type="button"
            class="btn btn-outline-danger btn-sm py-0 px-2 btn-remove-offer"
            data-idx="${idx}"
            ${offersState.length <= 1 ? "disabled" : ""}
            aria-label="Remove Offer ${idx + 1}">
            ×
          </button>
        </div>
        <label class="visually-hidden" for="offerCompany-${idx}">Company for Offer ${idx + 1}</label>
        <input
          type="text"
          class="form-control form-control-sm fw-bold mb-1 offer-meta-input"
          id="offerCompany-${idx}"
          data-idx="${idx}"
          data-field="company"
          value="${escapeHtml(offer.company)}"
          placeholder="Company Name">
        <label class="visually-hidden" for="offerRole-${idx}">Role for Offer ${idx + 1}</label>
        <input
          type="text"
          class="form-control form-control-sm offer-meta-input"
          id="offerRole-${idx}"
          data-idx="${idx}"
          data-field="role"
          value="${escapeHtml(offer.role)}"
          placeholder="Role Title">`;
            headerRow.appendChild(th);

            // 2. Score Cells per Criterion Row
            criteriaList.forEach((crit) => {
                const row = criteriaBody.querySelector(`tr[data-criterion-id="${crit.id}"]`);
                if (!row) return;
                const td = document.createElement("td");
                td.className = "text-center dynamic-offer-col";
                const currentScore = offer.scores[crit.id] ?? 5;
                td.innerHTML = `
          <label class="visually-hidden" for="score-${idx}-${crit.id}">
            ${escapeHtml(crit.label)} score for ${escapeHtml(offer.company)}
          </label>
          <input
            type="number"
            min="1"
            max="10"
            step="0.5"
            class="form-control form-control-sm text-center mx-auto offer-score-input"
            style="max-width: 85px;"
            id="score-${idx}-${crit.id}"
            data-idx="${idx}"
            data-criterion-id="${crit.id}"
            value="${currentScore}">`;
                row.appendChild(td);
            });

            // 3. Total Footer Cell
            const totalTh = document.createElement("th");
            totalTh.className = "text-center dynamic-offer-col offer-total-cell";
            totalTh.dataset.idx = String(idx);
            totalTh.textContent = "0.00 / 100";
            totalsRow.appendChild(totalTh);
        });

        if (addOfferBtn) {
            addOfferBtn.disabled = offersState.length >= MAX_OFFERS;
        }

        recalculateScores();
    }

    function recalculateScores() {
        const weights = getWeightsMap();
        const totalWeightUnits = Object.values(weights).reduce((acc, w) => acc + w, 0);

        const totalWeightCell = document.getElementById("totalWeightUnitsCell");
        if (totalWeightCell) totalWeightCell.textContent = String(totalWeightUnits);

        criteriaList.forEach((crit) => {
            const normCell = document.querySelector(`.norm-weight-cell[data-criterion-id="${crit.id}"]`);
            if (normCell && totalWeightUnits > 0) {
                const pct = ((weights[crit.id] / totalWeightUnits) * 100).toFixed(1);
                normCell.textContent = `${pct}%`;
            }
        });

        let bestScore = -1;
        let bestOffers = [];

        offersState.forEach((offer, idx) => {
            let weightedSum = 0;
            criteriaList.forEach((crit) => {
                const sc = parseFloat(offer.scores[crit.id] ?? 5);
                const w = weights[crit.id] || 1;
                weightedSum += sc * w;
            });
            const maxPossible = totalWeightUnits * 10;
            const normalized = maxPossible > 0 ? (weightedSum / maxPossible) * 100 : 0;
            offer._normalizedTotal = normalized;

            if (normalized > bestScore + 1e-6) {
                bestScore = normalized;
                bestOffers = [offer];
            } else if (Math.abs(normalized - bestScore) <= 1e-6) {
                bestOffers.push(offer);
            }

            const cell = document.querySelector(`.offer-total-cell[data-idx="${idx}"]`);
            if (cell) {
                cell.textContent = `${normalized.toFixed(2)} / 100`;
            }
        });

        document.querySelectorAll(".offer-total-cell").forEach((cell) => {
            const idx = parseInt(cell.dataset.idx, 10);
            const isTop = bestOffers.includes(offersState[idx]);
            cell.classList.toggle("table-success", isTop);
            cell.classList.toggle("text-success", isTop);
        });

        const winnerTitle = document.getElementById("winnerTitleText");
        const winnerScore = document.getElementById("winnerScoreText");
        if (winnerTitle && bestOffers.length) {
            winnerTitle.textContent = bestOffers
                .map((o) => `${o.company || "Unnamed Offer"} (${o.role || "Role"})`)
                .join(" & ");
        }
        if (winnerScore && bestScore >= 0) {
            winnerScore.textContent = `${bestScore.toFixed(2)} / 100`;
        }
    }

    function buildPayload(format) {
        return {
            weights: getWeightsMap(),
            offers: offersState.map((o) => ({
                offer_id: o.offer_id,
                company: o.company,
                role: o.role,
                scores: o.scores,
            })),
            format,
        };
    }

    async function downloadExport(format) {
        const payload = buildPayload(format);
        const resp = await fetch("/api/offers/export", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(payload),
        });

        if (!resp.ok) {
            const err = await resp.json().catch(() => ({}));
            showBanner("danger", err.message || "Could not export offer decision matrix.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        const blob = await resp.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = format === "json" ? "offer_decision_matrix.json" : "offer_decision_matrix.md";
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    }

    if (addOfferBtn) {
        addOfferBtn.addEventListener("click", () => {
            if (offersState.length >= MAX_OFFERS) return;
            const nextNum = offersState.length + 1;
            const defaultScores = {};
            criteriaList.forEach((c) => {
                defaultScores[c.id] = 7;
            });
            offersState.push({
                offer_id: `offer-${nextNum}`,
                company: `Company ${nextNum}`,
                role: "SDE-1",
                scores: defaultScores,
            });
            renderMatrixColumns();
        });
    }

    document.addEventListener("click", (e) => {
        const remBtn = e.target.closest(".btn-remove-offer");
        if (!remBtn) return;
        const idx = parseInt(remBtn.dataset.idx, 10);
        if (!Number.isNaN(idx) && offersState.length > 1) {
            offersState.splice(idx, 1);
            renderMatrixColumns();
        }
    });

    document.addEventListener("input", (e) => {
        if (e.target.classList.contains("criterion-weight-input")) {
            recalculateScores();
            return;
        }

        if (e.target.classList.contains("offer-meta-input")) {
            const idx = parseInt(e.target.dataset.idx, 10);
            const field = e.target.dataset.field;
            if (offersState[idx] && field) {
                offersState[idx][field] = e.target.value;
                recalculateScores();
            }
            return;
        }

        if (e.target.classList.contains("offer-score-input")) {
            const idx = parseInt(e.target.dataset.idx, 10);
            const cid = e.target.dataset.criterionId;
            let val = parseFloat(e.target.value || "5");
            if (Number.isNaN(val) || val < 1) val = 1;
            if (val > 10) val = 10;
            if (offersState[idx] && cid) {
                offersState[idx].scores[cid] = val;
                recalculateScores();
            }
        }
    });

    if (exportMdBtn) exportMdBtn.addEventListener("click", () => downloadExport("markdown"));
    if (exportJsonBtn) exportJsonBtn.addEventListener("click", () => downloadExport("json"));

    renderMatrixColumns();
});
