document.addEventListener("DOMContentLoaded", () => {
    let activeLang = "python";
    let lastGradedById = {};

    const form = document.getElementById("concurrencyLabForm");
    const container = document.getElementById("concScenariosContainer");
    const scoreBanner = document.getElementById("concScoreBanner");
    const alertBanner = document.getElementById("concAlertBanner");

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

    function syncCodeBlocksLanguage() {
        document.querySelectorAll(".conc-buggy-code").forEach((codeEl) => {
            codeEl.textContent =
                activeLang === "java" ? codeEl.dataset.java || "" : codeEl.dataset.python || "";
        });
        document.querySelectorAll(".conc-fixed-code").forEach((codeEl) => {
            codeEl.textContent =
                activeLang === "java" ? codeEl.dataset.java || "" : codeEl.dataset.python || "";
        });
    }

    document.querySelectorAll(".conc-lang-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            document.querySelectorAll(".conc-lang-btn").forEach((b) => {
                b.classList.remove("active", "btn-primary");
                b.classList.add("btn-outline-primary");
            });
            btn.classList.remove("btn-outline-primary");
            btn.classList.add("active", "btn-primary");
            activeLang = btn.dataset.lang || "python";
            syncCodeBlocksLanguage();
        });
    });

    function renderScenarios(scenarios) {
        if (!container) return;
        lastGradedById = {};
        if (scoreBanner) scoreBanner.classList.add("d-none");

        container.innerHTML = (scenarios || [])
            .map((sc) => {
                const snippet = activeLang === "java" ? sc.java_buggy : sc.python_buggy;
                const optsHtml = (sc.options || [])
                    .map(
                        (opt) => `
            <div class="form-check border rounded p-2 ps-4">
              <input
                class="form-check-input conc-option-radio"
                type="radio"
                name="conc_sc_${escapeHtml(sc.id)}"
                id="copt-${escapeHtml(sc.id)}-${opt.index}"
                value="${opt.index}">
              <label class="form-check-label small" for="copt-${escapeHtml(sc.id)}-${opt.index}">
                ${escapeHtml(opt.text)}
              </label>
            </div>`
                    )
                    .join("");

                return `
          <fieldset class="card shadow-sm conc-scenario-card" data-scenario-id="${escapeHtml(sc.id)}">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <strong class="small">Scenario ${sc.scenario_number}: ${escapeHtml(sc.title)}</strong>
              <div class="d-flex gap-1">
                <span class="badge bg-light text-dark border">${escapeHtml(sc.category_label)}</span>
                <span class="badge bg-secondary">${escapeHtml(sc.difficulty)}</span>
              </div>
            </div>
            <div class="card-body">
              <div class="mb-3">
                <div class="small fw-bold text-danger mb-1">Buggy Concurrent Code Snippet:</div>
                <pre class="bg-dark text-light rounded p-3 font-monospace small mb-0"><code class="conc-buggy-code" data-python="${escapeHtml(
                    sc.python_buggy
                )}" data-java="${escapeHtml(sc.java_buggy)}">${escapeHtml(snippet)}</code></pre>
              </div>
              <legend class="float-none w-auto h6 fw-bold mb-2">${escapeHtml(sc.question)}</legend>
              <div class="vstack gap-2">${optsHtml}</div>
              <div class="mt-3 d-none conc-fix-panel" id="fix-${escapeHtml(sc.id)}"></div>
            </div>
          </fieldset>`;
            })
            .join("");
    }

    document.querySelectorAll(".conc-cat-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            document.querySelectorAll(".conc-cat-btn").forEach((b) => {
                b.classList.remove("active", "btn-primary");
                b.classList.add("btn-outline-primary");
            });
            btn.classList.remove("btn-outline-primary");
            btn.classList.add("active", "btn-primary");

            const cat = btn.dataset.category || "all";
            const resp = await fetch(`/api/concurrency-lab/scenarios?category=${encodeURIComponent(cat)}`);
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderScenarios(data.scenarios);
            }
        });
    });

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const cards = Array.from(document.querySelectorAll(".conc-scenario-card"));
            const answers = cards.map((card) => {
                const scId = card.dataset.scenarioId;
                const checked = card.querySelector(".conc-option-radio:checked");
                return {
                    scenario_id: scId,
                    selected_index: checked ? parseInt(checked.value, 10) : null,
                };
            });

            const resp = await fetch("/api/concurrency-lab/grade", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ answers }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not grade concurrency scenarios.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            if (scoreBanner) {
                scoreBanner.className = `alert ${data.accuracy_pct >= 80 ? "alert-success" : "alert-warning"
                    } mb-4`;
                scoreBanner.innerHTML = `<strong>Concurrency Diagnostic Score: ${data.score} / ${data.total} (${data.accuracy_pct}%)</strong> — Review the step-by-step thread-safe fixes below.`;
            }

            (data.results || []).forEach((res) => {
                lastGradedById[res.id] = res;
                const card = document.querySelector(`.conc-scenario-card[data-scenario-id="${res.id}"]`);
                const fixPanel = document.getElementById(`fix-${res.id}`);
                if (!card || !fixPanel) return;

                card.classList.remove("border-success", "border-danger");
                card.classList.add(res.is_correct ? "border-success" : "border-danger");

                const stepsHtml = (res.step_by_step_fix || [])
                    .map((st) => `<li>${escapeHtml(st)}</li>`)
                    .join("");
                const fixedSnippet = activeLang === "java" ? res.java_fixed : res.python_fixed;

                fixPanel.className = "mt-3 border rounded p-3 bg-body-tertiary conc-fix-panel";
                fixPanel.innerHTML = `
          <div class="alert ${res.is_correct ? "alert-success" : "alert-danger"} py-2 px-3 small mb-2">
            <strong>${res.is_correct ? "Correct Diagnosis!" : "Incorrect Diagnosis."}</strong>
            <span class="badge bg-dark ms-1">${escapeHtml(res.bug_classification)}</span>
          </div>
          <div class="small fw-bold mb-1">Step-by-Step Fix Walkthrough:</div>
          <ul class="small mb-2 ps-3">${stepsHtml}</ul>
          <div class="small fw-bold text-success mb-1">Thread-Safe Fixed Code:</div>
          <pre class="bg-dark text-light rounded p-2 font-monospace small mb-0"><code class="conc-fixed-code" data-python="${escapeHtml(
                    res.python_fixed
                )}" data-java="${escapeHtml(res.java_fixed)}">${escapeHtml(fixedSnippet)}</code></pre>`;
            });
        });
    }
});
