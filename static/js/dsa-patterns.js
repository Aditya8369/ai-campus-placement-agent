document.addEventListener("DOMContentLoaded", () => {
    const nInput = document.getElementById("constraintNInput");
    const lookupBtn = document.getElementById("btnLookupConstraintN");
    const verdictBanner = document.getElementById("constraintLookupVerdict");

    const drillForm = document.getElementById("dsaCueDrillForm");
    const drillContainer = document.getElementById("dsaDrillQuestionsContainer");
    const newDrillBtn = document.getElementById("btnNewDsaDrill");
    const drillScoreBanner = document.getElementById("dsaDrillScoreBanner");

    const searchInput = document.getElementById("dsaPatternSearchInput");
    const patternsList = document.getElementById("dsaPatternsListContainer");
    const alertBanner = document.getElementById("dsaAlertBanner");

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

    async function runComplexityLookup() {
        const nVal = nInput ? nInput.value : 100000;
        const resp = await fetch("/api/dsa-patterns/complexity-lookup", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify({ n: nVal }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Enter a valid positive integer N.");
            return;
        }

        if (alertBanner) alertBanner.classList.add("d-none");
        const bucket = data.matched_bucket;
        if (verdictBanner) {
            verdictBanner.innerHTML = `For <strong>N = ${data.input_n.toLocaleString()}</strong> (${escapeHtml(
                bucket.constraint_label
            )}), target <strong>${escapeHtml(bucket.target_complexity)}</strong> — ${escapeHtml(
                bucket.rationale
            )}`;
        }

        document.querySelectorAll("#constraintComplexityTable tbody tr").forEach((tr) => {
            const isMatch = tr.dataset.bucketId === bucket.id;
            tr.classList.toggle("table-primary", isMatch);
            tr.classList.toggle("fw-semibold", isMatch);
        });
    }

    function renderDrillQuestions(questions) {
        if (!drillContainer) return;
        if (drillScoreBanner) drillScoreBanner.classList.add("d-none");

        drillContainer.innerHTML = (questions || [])
            .map((q) => {
                const optsHtml = (q.options || [])
                    .map(
                        (opt) => `
            <div class="col-md-6">
              <div class="form-check border rounded p-2 ps-4">
                <input
                  class="form-check-input dsa-drill-radio"
                  type="radio"
                  name="drill_${escapeHtml(q.drill_id)}"
                  id="d-${escapeHtml(q.drill_id)}-${escapeHtml(opt.pattern_id)}"
                  value="${escapeHtml(opt.pattern_id)}">
                <label class="form-check-label small" for="d-${escapeHtml(q.drill_id)}-${escapeHtml(
                            opt.pattern_id
                        )}">
                  <strong>${escapeHtml(opt.label)}</strong> <span class="text-muted font-monospace">(${escapeHtml(
                            opt.time_complexity
                        )})</span>
                </label>
              </div>
            </div>`
                    )
                    .join("");

                return `
          <fieldset class="border rounded p-3 dsa-drill-block" data-drill-id="${escapeHtml(q.drill_id)}">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <legend class="float-none w-auto h6 fw-bold mb-0">Scenario ${q.question_number}</legend>
              <span class="badge bg-light text-dark border font-monospace">${escapeHtml(q.constraint_hint)}</span>
            </div>
            <p class="small mb-2">${escapeHtml(q.scenario_prompt)}</p>
            <div class="row g-2">${optsHtml}</div>
            <div class="alert small mt-2 mb-0 d-none dsa-drill-explanation" id="exp-${escapeHtml(
                    q.drill_id
                )}"></div>
          </fieldset>`;
            })
            .join("");
    }

    function renderPatternCards(patterns) {
        if (!patternsList) return;
        if (!patterns.length) {
            patternsList.innerHTML = '<p class="text-center text-muted py-4 mb-0">No DSA patterns match your filter.</p>';
            return;
        }

        patternsList.innerHTML = patterns
            .map(
                (pat) => `
        <article class="border rounded p-3">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
            <div>
              <h3 class="h6 fw-bold text-primary mb-0">${escapeHtml(pat.name)}</h3>
              <small class="text-muted">${escapeHtml(pat.category)}</small>
            </div>
            <div class="d-flex align-items-center gap-2">
              <span class="badge bg-light text-dark border font-monospace">Time: ${escapeHtml(pat.time_complexity)}</span>
              <span class="badge bg-light text-dark border font-monospace">Space: ${escapeHtml(pat.space_complexity)}</span>
              <button
                type="button"
                class="btn btn-outline-primary btn-sm py-0 px-2 btn-copy-dsa-template"
                data-code="${escapeHtml(pat.template_code)}">
                Copy Template
              </button>
            </div>
          </div>
          <ul class="small mb-2 ps-3">
            ${(pat.cues || []).map((c) => `<li>${escapeHtml(c)}</li>`).join("")}
          </ul>
          <pre class="bg-light border rounded p-2 font-monospace small mb-0"><code>${escapeHtml(
                    pat.template_code
                )}</code></pre>
        </article>`
            )
            .join("");
    }

    if (lookupBtn) lookupBtn.addEventListener("click", runComplexityLookup);
    if (nInput) {
        nInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                e.preventDefault();
                runComplexityLookup();
            }
        });
    }

    if (newDrillBtn) {
        newDrillBtn.addEventListener("click", async () => {
            const resp = await fetch("/api/dsa-patterns/drill?count=5");
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderDrillQuestions(data.questions);
            }
        });
    }

    if (drillForm) {
        drillForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const blocks = Array.from(document.querySelectorAll(".dsa-drill-block"));
            const answers = blocks.map((blk) => {
                const drillId = blk.dataset.drillId;
                const checked = blk.querySelector(".dsa-drill-radio:checked");
                return {
                    drill_id: drillId,
                    selected_pattern_id: checked ? checked.value : "",
                };
            });

            const resp = await fetch("/api/dsa-patterns/drill/grade", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ answers }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not grade pattern drill.");
                return;
            }

            if (drillScoreBanner) {
                drillScoreBanner.className = `alert ${data.accuracy_pct >= 80 ? "alert-success" : "alert-warning"
                    } mb-3`;
                drillScoreBanner.innerHTML = `<strong>Pattern Recall Score: ${data.score} / ${data.total} (${data.accuracy_pct}%)</strong>`;
            }

            (data.results || []).forEach((item) => {
                const expBox = document.getElementById(`exp-${item.drill_id}`);
                if (!expBox) return;
                expBox.className = `alert ${item.is_correct ? "alert-success" : "alert-danger"
                    } small mt-2 mb-0 dsa-drill-explanation`;
                expBox.innerHTML = `<strong>${item.is_correct ? "Correct!" : `Incorrect (Pattern: ${escapeHtml(item.correct_pattern_name)}).`
                    }</strong> ${escapeHtml(item.explanation)}`;
            });
        });
    }

    if (searchInput) {
        searchInput.addEventListener("input", async () => {
            const q = searchInput.value.trim();
            const resp = await fetch(`/api/dsa-patterns?q=${encodeURIComponent(q)}`);
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderPatternCards(data.patterns);
            }
        });
    }

    document.addEventListener("click", async (e) => {
        const copyBtn = e.target.closest(".btn-copy-dsa-template");
        if (!copyBtn) return;
        const code = copyBtn.dataset.code || "";
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(code);
            }
            const orig = copyBtn.textContent;
            copyBtn.textContent = "Copied!";
            setTimeout(() => {
                copyBtn.textContent = orig;
            }, 1600);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard.");
        }
    });
});
