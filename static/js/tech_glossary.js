document.addEventListener("DOMContentLoaded", () => {
    const categorySelect = document.getElementById("glossaryCategoryFilter");
    const searchInput = document.getElementById("glossarySearchInput");
    const termsGrid = document.getElementById("glossaryTermsGrid");
    const matchBadge = document.getElementById("glossaryMatchCountBadge");

    const quizForm = document.getElementById("glossaryQuickQuizForm");
    const quizContainer = document.getElementById("quizQuestionsContainer");
    const newQuizBtn = document.getElementById("btnGenerateNewQuiz");
    const scoreBanner = document.getElementById("quizScoreResultBanner");
    const alertBanner = document.getElementById("glossaryAlertBanner");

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

    function renderGlossaryCards(directory) {
        if (!termsGrid) return;
        if (matchBadge) {
            matchBadge.textContent = `${directory.matched_count} / ${directory.total_terms} Terms`;
        }

        const terms = directory.terms || [];
        if (!terms.length) {
            termsGrid.innerHTML = `
        <div class="col-12">
          <p class="text-center text-muted py-4 mb-0">
            No glossary terms match your current search or category filter.
          </p>
        </div>`;
            return;
        }

        termsGrid.innerHTML = terms
            .map(
                (term) => `
        <div class="col-md-6">
          <article class="border rounded p-3 h-100 d-flex flex-column justify-content-between">
            <div>
              <div class="d-flex justify-content-between align-items-start gap-2 mb-1">
                <h3 class="h6 fw-bold text-primary mb-0">${escapeHtml(term.acronym)}</h3>
                <span class="badge bg-light text-dark border">${escapeHtml(term.category_label)}</span>
              </div>
              <div class="small fw-semibold text-muted mb-2">${escapeHtml(term.full_name)}</div>
              <p class="small mb-2">${escapeHtml(term.definition)}</p>
            </div>
            ${term.interview_example
                        ? `<div class="p-2 rounded bg-body-tertiary border small text-muted">
                     <strong>Interview Context:</strong> ${escapeHtml(term.interview_example)}
                   </div>`
                        : ""
                    }
          </article>
        </div>`
            )
            .join("");
    }

    async function filterGlossary() {
        const category = categorySelect ? categorySelect.value : "all";
        const q = searchInput ? searchInput.value.trim() : "";
        const params = new URLSearchParams({ category, q });

        const resp = await fetch(`/api/glossary/terms?${params.toString()}`);
        const data = await resp.json();
        if (resp.ok && data.success) {
            renderGlossaryCards(data);
        }
    }

    function renderQuizQuestions(questions) {
        if (!quizContainer) return;
        if (scoreBanner) scoreBanner.classList.add("d-none");

        quizContainer.innerHTML = (questions || [])
            .map((q) => {
                const optsHtml = (q.options || [])
                    .map(
                        (opt) => `
            <div class="form-check">
              <input
                class="form-check-input quiz-option-radio"
                type="radio"
                name="quiz_q_${q.question_number}"
                id="q${q.question_number}_${escapeHtml(opt.option_id)}"
                value="${escapeHtml(opt.text)}">
              <label class="form-check-label small" for="q${q.question_number}_${escapeHtml(opt.option_id)}">
                <strong>${escapeHtml(opt.option_id)}.</strong> ${escapeHtml(opt.text)}
              </label>
            </div>`
                    )
                    .join("");

                return `
          <fieldset class="border rounded p-3 quiz-question-block" data-term-id="${escapeHtml(q.term_id)}">
            <legend class="float-none w-auto px-2 h6 fw-bold mb-2">
              Q${q.question_number}. ${escapeHtml(q.prompt)}
            </legend>
            <div class="vstack gap-2">${optsHtml}</div>
            <div class="small mt-2 d-none quiz-explanation-box" id="exp-${escapeHtml(q.term_id)}"></div>
          </fieldset>`;
            })
            .join("");
    }

    if (categorySelect) categorySelect.addEventListener("change", filterGlossary);
    if (searchInput) searchInput.addEventListener("input", filterGlossary);

    if (newQuizBtn) {
        newQuizBtn.addEventListener("click", async () => {
            const category = categorySelect ? categorySelect.value : "all";
            const resp = await fetch(
                `/api/glossary/quiz?count=5&category=${encodeURIComponent(category)}`
            );
            const data = await resp.json();
            if (resp.ok && data.success) {
                renderQuizQuestions(data.questions);
            }
        });
    }

    if (quizForm) {
        quizForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const blocks = Array.from(document.querySelectorAll(".quiz-question-block"));
            const answers = blocks.map((blk) => {
                const termId = blk.dataset.termId;
                const checkedRadio = blk.querySelector(".quiz-option-radio:checked");
                return {
                    term_id: termId,
                    selected_text: checkedRadio ? checkedRadio.value : "",
                };
            });

            const resp = await fetch("/api/glossary/quiz/grade", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ answers }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showBanner("danger", data.message || "Could not grade quiz.");
                return;
            }

            if (alertBanner) alertBanner.classList.add("d-none");
            if (scoreBanner) {
                scoreBanner.className = `alert ${data.score_pct >= 80 ? "alert-success" : "alert-warning"
                    } mb-3`;
                scoreBanner.innerHTML = `<strong>Score: ${data.score} / ${data.total} (${data.score_pct}%)</strong> — ${escapeHtml(
                    data.feedback_banner
                )}`;
            }

            (data.results || []).forEach((res) => {
                const expBox = document.getElementById(`exp-${res.term_id}`);
                const fieldset = document.querySelector(
                    `.quiz-question-block[data-term-id="${res.term_id}"]`
                );
                if (!expBox || !fieldset) return;

                fieldset.classList.remove("border-success", "border-danger");
                fieldset.classList.add(res.is_correct ? "border-success" : "border-danger");

                expBox.className = `alert ${res.is_correct ? "alert-success" : "alert-danger"
                    } py-2 px-3 small mt-2 mb-0 quiz-explanation-box`;
                expBox.innerHTML = `<strong>${res.is_correct ? "Correct!" : "Incorrect."
                    }</strong> ${escapeHtml(res.explanation)}`;
            });
        });
    }
});
