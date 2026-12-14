document.addEventListener("DOMContentLoaded", () => {
    const drillForm = document.getElementById("httpApiDrillForm");
    const scenariosContainer = document.getElementById("httpScenariosContainer");
    const shuffleBtn = document.getElementById("btnShuffleHttpDrill");
    const alertBanner = document.getElementById("httpDrillAlertBanner");
    const resultsBanner = document.getElementById("httpDrillResultsBanner");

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

    function renderScenarioCards(scenarios) {
        if (!scenariosContainer) return;
        if (resultsBanner) resultsBanner.classList.add("d-none");
        if (alertBanner) alertBanner.classList.add("d-none");

        scenariosContainer.innerHTML = (scenarios || [])
            .map((sc) => {
                const optsHtml = (sc.options || [])
                    .map(
                        (opt) => `
            <div class="form-check border rounded p-2 ps-4">
              <input
                class="form-check-input http-option-radio"
                type="radio"
                name="http_sc_${escapeHtml(sc.id)}"
                id="opt-${escapeHtml(sc.id)}-${opt.index}"
                value="${opt.index}">
              <label class="form-check-label small" for="opt-${escapeHtml(sc.id)}-${opt.index}">
                ${escapeHtml(opt.text)}
              </label>
            </div>`
                    )
                    .join("");

                return `
          <fieldset class="card shadow-sm http-scenario-card" data-scenario-id="${escapeHtml(sc.id)}">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <div>
                <span class="fw-bold small">Scenario ${sc.scenario_number}: ${escapeHtml(sc.title)}</span>
              </div>
              <div class="d-flex gap-1">
                <span class="badge bg-light text-dark border">${escapeHtml(sc.category_label)}</span>
                <span class="badge bg-secondary">${escapeHtml(sc.difficulty)}</span>
              </div>
            </div>
            <div class="card-body">
              <div class="p-3 rounded bg-body-tertiary border small mb-3">
                <strong class="text-danger d-block mb-1">Production API Bug / Edge Case:</strong>
                ${escapeHtml(sc.api_bug_context)}
              </div>
              <legend class="float-none w-auto h6 fw-bold mb-2">${escapeHtml(sc.question)}</legend>
              <div class="vstack gap-2">${optsHtml}</div>
              <div class="alert small mt-3 mb-0 d-none http-rfc-explanation-box" id="exp-${escapeHtml(
                    sc.id
                )}"></div>
            </div>
          </fieldset>`;
            })
            .join("");
    }

    async function reloadScenarios(shuffle = false) {
        const activeBtn = document.querySelector(".http-cat-btn.active");
        const category = activeBtn ? activeBtn.dataset.category : "all";
        const params = new URLSearchParams({
            category,
            ...(shuffle ? { shuffle: "1" } : {}),
        });

        const resp = await fetch(`/api/http-drill/scenarios?${params.toString()}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderScenarioCards(data.scenarios);
        }
    }

    document.querySelectorAll(".http-cat-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            document.querySelectorAll(".http-cat-btn").forEach((b) => {
                b.classList.remove("active", "btn-primary");
                b.classList.add("btn-outline-primary");
            });
            btn.classList.remove("btn-outline-primary");
            btn.classList.add("active", "btn-primary");
            await reloadScenarios(false);
        });
    });

    if (shuffleBtn) {
        shuffleBtn.addEventListener("click", () => reloadScenarios(true));
    }

    if (drillForm) {
        drillForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const cards = Array.from(document.querySelectorAll(".http-scenario-card"));
            const answers = cards.map((card) => {
                const scId = card.dataset.scenarioId;
                const checked = card.querySelector(".http-option-radio:checked");
                return {
                    scenario_id: scId,
                    selected_index: checked ? parseInt(checked.value, 10) : null,
                };
            });

            const resp = await fetch("/api/http-drill/grade", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ answers }),
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not grade HTTP/REST scenarios.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            if (resultsBanner) {
                resultsBanner.classList.remove("d-none");
                document.getElementById(
                    "httpDrillScoreBadge"
                ).textContent = `${data.score} / ${data.total} (${data.accuracy_pct}%)`;
                document.getElementById("httpDrillVerdictText").textContent = data.verdict;

                const breakdownRow = document.getElementById("httpCategoryBreakdownRow");
                if (breakdownRow) {
                    breakdownRow.innerHTML = (data.category_breakdown || [])
                        .map(
                            (c) => `
              <div class="col-md-3">
                <div class="border rounded p-2 bg-body-tertiary small">
                  <div class="fw-bold">${escapeHtml(c.category_label)}</div>
                  <div>${c.correct} / ${c.total} (${c.accuracy_pct}%)</div>
                </div>
              </div>`
                        )
                        .join("");
                }
            }

            (data.results || []).forEach((res) => {
                const card = document.querySelector(`.http-scenario-card[data-scenario-id="${res.id}"]`);
                const expBox = document.getElementById(`exp-${res.id}`);
                if (!card || !expBox) return;

                card.classList.remove("border-success", "border-danger");
                card.classList.add(res.is_correct ? "border-success" : "border-danger");

                expBox.className = `alert ${res.is_correct ? "alert-success" : "alert-danger"
                    } small mt-3 mb-0 http-rfc-explanation-box`;
                expBox.innerHTML = `
          <div class="fw-bold mb-1">
            ${res.is_correct ? "Correct!" : "Incorrect."}
            <span class="badge bg-dark font-monospace ms-1">${escapeHtml(res.rfc_reference)}</span>
          </div>
          <div class="mb-1"><strong>Expected Answer:</strong> ${escapeHtml(res.correct_text)}</div>
          <div>${escapeHtml(res.explanation)}</div>`;
            });

            if (resultsBanner) {
                resultsBanner.scrollIntoView({ behavior: "smooth", block: "nearest" });
            }
        });
    }
});
