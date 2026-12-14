document.addEventListener("DOMContentLoaded", () => {
    const initialEl = document.getElementById("initialPatternsJson");
    let currentPatterns = initialEl ? JSON.parse(initialEl.textContent) : [];
    let activeLang = "python";

    const catalogContainer = document.getElementById("patternsCatalogContainer");
    const catSelect = document.getElementById("dpCategorySelect");
    const searchInput = document.getElementById("dpSearchInput");
    const quizForm = document.getElementById("dpRefactoringQuizForm");
    const quizContainer = document.getElementById("dpQuizQuestionsContainer");
    const reloadQuizBtn = document.getElementById("btnReloadDpQuiz");
    const quizScoreBanner = document.getElementById("dpQuizScoreBanner");
    const alertBanner = document.getElementById("dpAlertBanner");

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

    function renderPatternCards(patterns) {
        if (!catalogContainer) return;
        currentPatterns = patterns || [];

        if (!currentPatterns.length) {
            catalogContainer.innerHTML =
                '<p class="text-center text-muted py-4">No OOP design patterns match your filter.</p>';
            return;
        }

        catalogContainer.innerHTML = currentPatterns
            .map((pat) => {
                const beforeCode = activeLang === "java" ? pat.before_java : pat.before_python;
                const afterCode = activeLang === "java" ? pat.after_java : pat.after_python;
                const solidBadges = (pat.solid_principles || [])
                    .map((sp) => `<span class="badge bg-light text-dark border">${escapeHtml(sp)}</span>`)
                    .join(" ");

                return `
          <article class="card shadow-sm">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
              <h2 class="h5 mb-0 fw-bold text-primary">${escapeHtml(pat.name)}</h2>
              <div class="d-flex flex-wrap gap-1">
                <span class="badge bg-secondary">${escapeHtml(pat.gof_category)}</span>
                ${solidBadges}
              </div>
            </div>
            <div class="card-body">
              <div class="row g-2 small mb-3">
                <div class="col-md-6">
                  <div class="p-2 rounded bg-danger-subtle border border-danger-subtle h-100">
                    <strong class="text-danger">Code Smell:</strong> ${escapeHtml(pat.code_smell_summary)}
                  </div>
                </div>
                <div class="col-md-6">
                  <div class="p-2 rounded bg-success-subtle border border-success-subtle h-100">
                    <strong class="text-success">SOLID Refactoring Guide:</strong> ${escapeHtml(pat.refactoring_guide)}
                  </div>
                </div>
              </div>
              <div class="row g-3">
                <div class="col-md-6">
                  <div class="border rounded p-2 bg-body-tertiary h-100">
                    <div class="small fw-bold text-danger mb-1">Before (Code Smell)</div>
                    <pre class="bg-dark text-light rounded p-2 font-monospace small mb-0"><code>${escapeHtml(
                    beforeCode
                )}</code></pre>
                  </div>
                </div>
                <div class="col-md-6">
                  <div class="border rounded p-2 bg-body-tertiary h-100">
                    <div class="d-flex justify-content-between align-items-center mb-1">
                      <span class="small fw-bold text-success">After (Clean Pattern)</span>
                      <button
                        type="button"
                        class="btn btn-outline-success btn-sm py-0 px-2 btn-copy-clean-pattern"
                        data-code="${escapeHtml(afterCode)}">
                        Copy Clean Code
                      </button>
                    </div>
                    <pre class="bg-dark text-light rounded p-2 font-monospace small mb-0"><code>${escapeHtml(
                    afterCode
                )}</code></pre>
                  </div>
                </div>
              </div>
            </div>
          </article>`;
            })
            .join("");
    }

    async function refreshPatterns() {
        const params = new URLSearchParams({
            category: catSelect ? catSelect.value : "all",
            q: searchInput ? searchInput.value.trim() : "",
        });
        const resp = await fetch(`/api/design-patterns?${params.toString()}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderPatternCards(data.patterns);
        }
    }

    document.querySelectorAll(".dp-lang-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            document.querySelectorAll(".dp-lang-btn").forEach((b) => {
                b.classList.remove("active", "btn-primary");
                b.classList.add("btn-outline-primary");
            });
            btn.classList.remove("btn-outline-primary");
            btn.classList.add("active", "btn-primary");
            activeLang = btn.dataset.lang || "python";
            renderPatternCards(currentPatterns);
        });
    });

    if (catSelect) catSelect.addEventListener("change", refreshPatterns);
    if (searchInput) searchInput.addEventListener("input", refreshPatterns);

    document.addEventListener("click", async (e) => {
        const btn = e.target.closest(".btn-copy-clean-pattern");
        if (!btn) return;
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(btn.dataset.code || "");
            }
            const orig = btn.textContent;
            btn.textContent = "Copied!";
            setTimeout(() => {
                btn.textContent = orig;
            }, 1500);
        } catch (err) {
            showBanner("danger", "Unable to access clipboard.");
        }
    });

    if (reloadQuizBtn && quizContainer) {
        reloadQuizBtn.addEventListener("click", async () => {
            const resp = await fetch("/api/design-patterns/quiz?count=5");
            const data = await resp.json();
            if (!resp.ok || !data.success) return;
            if (quizScoreBanner) quizScoreBanner.classList.add("d-none");

            quizContainer.innerHTML = (data.questions || [])
                .map(
                    (q) => `
          <fieldset class="border rounded p-3 dp-quiz-block" data-quiz-id="${escapeHtml(q.quiz_id)}">
            <legend class="float-none w-auto h6 fw-bold mb-2">Scenario ${q.question_number}</legend>
            <p class="small mb-2">${escapeHtml(q.prompt)}</p>
            <div class="row g-2">
              ${(q.options || [])
                            .map(
                                (opt) => `
                  <div class="col-md-6">
                    <div class="form-check border rounded p-2 ps-4">
                      <input class="form-check-input dp-quiz-radio" type="radio" name="dp_q_${escapeHtml(
                                    q.quiz_id
                                )}" id="dp-${escapeHtml(q.quiz_id)}-${escapeHtml(opt.pattern_id)}" value="${escapeHtml(
                                    opt.pattern_id
                                )}">
                      <label class="form-check-label small" for="dp-${escapeHtml(q.quiz_id)}-${escapeHtml(
                                    opt.pattern_id
                                )}">
                        <strong>${escapeHtml(opt.label)}</strong> <span class="text-muted">(${escapeHtml(
                                    opt.gof_category
                                )})</span>
                      </label>
                    </div>
                  </div>`
                            )
                            .join("")}
            </div>
            <div class="alert small mt-2 mb-0 d-none dp-quiz-explanation" id="exp-${escapeHtml(
                                q.quiz_id
                            )}"></div>
          </fieldset>`
                )
                .join("");
        });
    }

    if (quizForm) {
        quizForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const blocks = Array.from(document.querySelectorAll(".dp-quiz-block"));
            const answers = blocks.map((blk) => {
                const quizId = blk.dataset.quizId;
                const checked = blk.querySelector(".dp-quiz-radio:checked");
                return {
                    quiz_id: quizId,
                    selected_pattern_id: checked ? checked.value : "",
                };
            });

            const resp = await fetch("/api/design-patterns/quiz/grade", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ answers }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not grade refactoring quiz.");
                return;
            }

            if (quizScoreBanner) {
                quizScoreBanner.className = `alert ${data.accuracy_pct >= 80 ? "alert-success" : "alert-warning"
                    } mb-3`;
                quizScoreBanner.innerHTML = `<strong>LLD Refactoring Score: ${data.score} / ${data.total} (${data.accuracy_pct}%)</strong>`;
            }

            (data.results || []).forEach((res) => {
                const expEl = document.getElementById(`exp-${res.quiz_id}`);
                if (!expEl) return;
                expEl.className = `alert ${res.is_correct ? "alert-success" : "alert-danger"
                    } small mt-2 mb-0 dp-quiz-explanation`;
                expEl.innerHTML = `<strong>${res.is_correct ? "Correct!" : `Incorrect (Pattern: ${escapeHtml(res.correct_pattern_name)}).`
                    }</strong> ${escapeHtml(res.explanation)}`;
            });
        });
    }
});
