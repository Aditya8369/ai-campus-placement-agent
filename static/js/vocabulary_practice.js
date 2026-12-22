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

  function filterVocabularyWords(words, category, searchQuery) {
    const cleanCat = String(category || "all").trim().toLowerCase();
    const q = String(searchQuery || "").trim().toLowerCase();
    return (words || []).filter((w) => {
      if (cleanCat !== "all" && String(w.category || "").toLowerCase() !== cleanCat) {
        return false;
      }
      if (q) {
        const hay = [w.word, w.meaning, w.example, w.common_confusions]
          .map((s) => String(s || "").toLowerCase())
          .join(" ");
        if (!hay.includes(q)) {
          return false;
        }
      }
      return true;
    });
  }

  function badgeClassForStatus(status) {
    if (status === "mastered") {
      return "bg-success-subtle text-success border-success-subtle";
    }
    if (status === "needs_review") {
      return "bg-danger-subtle text-danger border-danger-subtle";
    }
    if (status === "learning") {
      return "bg-info-subtle text-info-emphasis border-info-subtle";
    }
    return "bg-light text-secondary border";
  }

  function initVocabularyPage() {
    if (typeof document === "undefined") {
      return;
    }

    const wordsEl = document.getElementById("vocabInitialWordsJson");
    const quizEl = document.getElementById("vocabInitialQuizJson");
    const catsEl = document.getElementById("vocabCategoriesJson");
    const quizBody = document.getElementById("vocabQuizCardBody");
    const wordsGrid = document.getElementById("vocabWordsGrid");
    if (!wordsEl || !quizEl || !quizBody || !wordsGrid) {
      return;
    }

    let allWords = [];
    let quizItems = [];
    let categories = [];
    try {
      allWords = JSON.parse(wordsEl.textContent || "[]");
      quizItems = JSON.parse(quizEl.textContent || "[]");
      categories = JSON.parse((catsEl && catsEl.textContent) || "[]");
    } catch (e) {
      allWords = [];
      quizItems = [];
      categories = [];
    }

    const catTitleMap = new Map();
    categories.forEach((c) => {
      if (c && c.key) {
        catTitleMap.set(c.key, c.title || c.key);
      }
    });

    const catButtons = Array.from(document.querySelectorAll(".vocab-cat-btn"));
    const searchInput = document.getElementById("vocabSearchInput");
    const btnQuizTab = document.getElementById("btnVocabQuizTab");
    const btnBrowseTab = document.getElementById("btnVocabBrowseTab");
    const btnReloadQuiz = document.getElementById("btnReloadDailyQuiz");
    const quizSection = document.getElementById("vocabDailyQuizSection");
    const browseSection = document.getElementById("vocabWordListSection");
    const quizProgressEl = document.getElementById("vocabQuizProgress");
    const browseCountEl = document.getElementById("vocabBrowseCount");
    const liveRegion = document.getElementById("vocabLiveRegion");

    const streakEl = document.getElementById("vocabCurrentStreak");
    const longestEl = document.getElementById("vocabLongestStreak");
    const accuracyEl = document.getElementById("vocabAccuracyPct");
    const answeredEl = document.getElementById("vocabAnsweredCount");
    const csrfMeta = document.querySelector("meta[name=\"csrf-token\"]");
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

    let activeCategory = "all";
    const activeBtn = catButtons.find((b) => b.classList.contains("active"));
    if (activeBtn && activeBtn.dataset.category) {
      activeCategory = activeBtn.dataset.category;
    }
    let quizIdx = 0;
    let quizSessionScore = 0;

    function announce(msg) {
      if (liveRegion) {
        liveRegion.textContent = msg;
      }
    }

    function updateStatsStrip(stats) {
      if (!stats) {
        return;
      }
      if (streakEl) {
        streakEl.textContent = String(stats.current_streak || 0) + "d";
      }
      if (longestEl) {
        longestEl.textContent = String(stats.longest_streak || 0);
      }
      if (answeredEl) {
        answeredEl.textContent = String(stats.total_answered || 0);
      }
      if (accuracyEl) {
        const totalAns = Number(stats.total_answered || 0);
        const totalRight = Number(stats.total_correct || 0);
        const pct = totalAns > 0 ? Math.round((totalRight / totalAns) * 100) : 0;
        accuracyEl.textContent = pct + "%";
      }
    }

    function renderBrowseGrid() {
      const searchVal = searchInput ? searchInput.value : "";
      const filtered = filterVocabularyWords(allWords, activeCategory, searchVal);
      if (browseCountEl) {
        browseCountEl.textContent = `${filtered.length} words shown`;
      }
      if (btnBrowseTab) {
        btnBrowseTab.innerHTML =
          "<i class=\"fa-solid fa-book-open me-1\" aria-hidden=\"true\"></i> " +
          `Explore Word List (${filtered.length})`;
      }

      if (filtered.length === 0) {
        wordsGrid.innerHTML =
          "<div class=\"col-12\"><div class=\"alert alert-secondary rounded-4\">" +
          "No vocabulary entries match this category and search query.</div></div>";
        return;
      }

      wordsGrid.innerHTML = filtered
        .map((w) => {
          const catLabel = escapeTextHtml(catTitleMap.get(w.category) || w.category);
          const statusCls = badgeClassForStatus(w.mastery_status);
          const statusText = escapeTextHtml(
            String(w.mastery_status || "new").replace("_", " ")
          );
          return (
            "<div class=\"col-md-6\">" +
            "<article class=\"card h-100 border-0 shadow-sm rounded-4 p-3 p-md-4\">" +
            "<div class=\"d-flex justify-content-between align-items-start gap-2 mb-2\">" +
            "<div>" +
            `<h3 class="h5 fw-bold mb-0">${escapeTextHtml(w.word)}</h3>` +
            `<span class="small text-muted">${escapeTextHtml(w.part_of_speech)} ` +
            `&bull; ${catLabel}</span>` +
            "</div>" +
            `<span class="badge border rounded-pill text-capitalize ${statusCls}">` +
            `${statusText}</span>` +
            "</div>" +
            `<p class="small text-dark mb-2"><strong>Meaning:</strong> ` +
            `${escapeTextHtml(w.meaning)}</p>` +
            `<p class="small text-secondary mb-2"><strong>Example:</strong> ` +
            `<em>${escapeTextHtml(w.example)}</em></p>` +
            `<p class="small text-muted mb-0"><strong>Common confusion:</strong> ` +
            `${escapeTextHtml(w.common_confusions)}</p>` +
            "</article></div>"
          );
        })
        .join("");
    }

    function renderQuizQuestion() {
      if (!quizItems || quizItems.length === 0) {
        if (quizProgressEl) {
          quizProgressEl.textContent = "0 of 0";
        }
        quizBody.innerHTML =
          "<div class=\"alert alert-secondary rounded-4\">No quiz items available.</div>";
        return;
      }

      if (quizIdx >= quizItems.length) {
        if (quizProgressEl) {
          quizProgressEl.textContent = `Completed (${quizItems.length} of ${quizItems.length})`;
        }
        quizBody.innerHTML =
          "<div class=\"alert alert-success rounded-4 p-4\">" +
          `<h3 class="h5 fw-bold mb-1">Daily Quiz Complete: ${quizSessionScore} / ` +
          `${quizItems.length} correct</h3>` +
          "<p class=\"small mb-3\">Spaced-repetition review intervals and your streak " +
          "have been saved.</p>" +
          "<button type=\"button\" class=\"btn btn-primary btn-sm rounded-pill px-4\" " +
          "id=\"btnStartAnotherQuiz\">Practice Next Batch</button></div>";
        const restartBtn = document.getElementById("btnStartAnotherQuiz");
        if (restartBtn) {
          restartBtn.addEventListener("click", fetchDailyQuiz);
        }
        return;
      }

      const item = quizItems[quizIdx];
      if (quizProgressEl) {
        quizProgressEl.textContent = `Question ${quizIdx + 1} of ${quizItems.length}`;
      }

      const catLabel = escapeTextHtml(catTitleMap.get(item.category) || item.category);
      const dueTag = item.is_due
        ? "<span class=\"badge bg-warning-subtle text-warning-emphasis border " +
          "border-warning-subtle rounded-pill\">Due Review</span>"
        : "<span class=\"badge bg-light text-secondary border rounded-pill\">" +
          escapeTextHtml(item.mastery_status || "new") +
          "</span>";

      const choiceButtons = (item.choices || [])
        .map((choiceText, idx) => {
          return (
            `<button type="button" class="btn btn-outline-secondary text-start ` +
            `rounded-3 p-3 vocab-choice-btn" data-choice-idx="${idx}">` +
            `<span class="fw-bold me-2">${String.fromCharCode(65 + idx)}.</span>` +
            `${escapeTextHtml(choiceText)}</button>`
          );
        })
        .join("");

      quizBody.innerHTML =
        "<div class=\"border rounded-4 p-3 p-md-4 bg-light mb-3\">" +
        "<div class=\"d-flex justify-content-between align-items-center gap-2 mb-2\">" +
        `<span class="small fw-semibold text-primary">${catLabel} &bull; ` +
        `${escapeTextHtml(item.part_of_speech)}</span>${dueTag}</div>` +
        `<h3 class="h3 fw-bold text-dark mb-1">${escapeTextHtml(item.word)}</h3>` +
        "<p class=\"small text-secondary mb-0\">Select the closest meaning:</p>" +
        "</div>" +
        `<div class="d-grid gap-2 mb-3" id="vocabChoicesList">${choiceButtons}</div>` +
        "<div id=\"vocabQuestionFeedback\" class=\"d-none rounded-4 border p-3\"></div>";

      Array.from(quizBody.querySelectorAll(".vocab-choice-btn")).forEach((btn) => {
        btn.addEventListener("click", () => handleQuizChoice(item, Number(btn.dataset.choiceIdx)));
      });
    }

    async function handleQuizChoice(item, chosenIdx) {
      const choiceBtns = Array.from(quizBody.querySelectorAll(".vocab-choice-btn"));
      choiceBtns.forEach((b) => {
        b.disabled = true;
      });
      const selectedMeaning = (item.choices || [])[chosenIdx] || "";
      let result = null;

      try {
        const res = await fetch("/api/vocabulary/quiz/answer", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken,
          },
          body: JSON.stringify({
            word_id: item.word_id,
            selected_meaning: selectedMeaning,
            selected_index: chosenIdx,
            choices: item.choices,
          }),
        });
        if (res.ok) {
          result = await res.json();
        }
      } catch (e) {
        result = null;
      }

      const isCorrect = result ? Boolean(result.is_correct) : chosenIdx === item.correct_index;
      if (isCorrect) {
        quizSessionScore += 1;
      }

      choiceBtns.forEach((btn, idx) => {
        if (idx === item.correct_index) {
          btn.classList.remove("btn-outline-secondary");
          btn.classList.add("btn-success");
        } else if (idx === chosenIdx && !isCorrect) {
          btn.classList.remove("btn-outline-secondary");
          btn.classList.add("btn-danger");
        }
      });

      if (result && result.student_stats) {
        updateStatsStrip(result.student_stats);
      }

      const intervalDays =
        result && result.word_progress ? result.word_progress.interval_days : isCorrect ? 1 : 0;
      const scheduleNote =
        intervalDays > 0
          ? `Next review in ${intervalDays} day(s).`
          : "Re-queued immediately for extra review.";

      const fbBox = document.getElementById("vocabQuestionFeedback");
      if (fbBox) {
        fbBox.classList.remove("d-none");
        fbBox.classList.add(isCorrect ? "bg-success-subtle" : "bg-warning-subtle");
        const statusTitle = isCorrect ? "Correct!" : "Review Needed";
        const safeMeaning = escapeTextHtml(item.meaning);
        fbBox.innerHTML =
          `<div class="fw-bold mb-1">${statusTitle} &bull; ${escapeTextHtml(scheduleNote)}</div>` +
          `<div class="small mb-1"><strong>Meaning:</strong> ${safeMeaning}</div>` +
          `<div class="small mb-1"><strong>Example:</strong> ` +
          `<em>${escapeTextHtml(item.example)}</em></div>` +
          `<div class="small mb-3"><strong>Common confusion:</strong> ` +
          `${escapeTextHtml(item.common_confusions)}</div>` +
          "<button type=\"button\" class=\"btn btn-primary btn-sm rounded-pill px-4\" " +
          "id=\"btnNextVocabItem\">Next Word &rarr;</button>";
        const nextBtn = document.getElementById("btnNextVocabItem");
        if (nextBtn) {
          nextBtn.addEventListener("click", () => {
            quizIdx += 1;
            renderQuizQuestion();
          });
        }
      }
      announce(`${item.word}: ${isCorrect ? "Correct" : "Needs review"}. ${scheduleNote}`);
    }

    async function fetchDailyQuiz() {
      try {
        const res = await fetch(
          `/api/vocabulary/daily-quiz?category=${encodeURIComponent(activeCategory)}&count=8`
        );
        const data = await res.json();
        if (data.success) {
          quizItems = data.quiz_items || [];
          quizIdx = 0;
          quizSessionScore = 0;
          updateStatsStrip(data.student_stats);
          renderQuizQuestion();
        }
      } catch (e) {
        quizIdx = 0;
        renderQuizQuestion();
      }
    }

    catButtons.forEach((btn) => {
      btn.addEventListener("click", function () {
        catButtons.forEach((b) => {
          b.classList.remove("btn-primary", "active");
          b.classList.add("btn-outline-primary");
        });
        this.classList.remove("btn-outline-primary");
        this.classList.add("btn-primary", "active");
        activeCategory = this.dataset.category || "all";
        renderBrowseGrid();
        fetchDailyQuiz();
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", renderBrowseGrid);
    }

    if (btnReloadQuiz) {
      btnReloadQuiz.addEventListener("click", fetchDailyQuiz);
    }

    if (btnQuizTab && btnBrowseTab && quizSection && browseSection) {
      btnQuizTab.addEventListener("click", () => {
        btnQuizTab.classList.replace("btn-outline-primary", "btn-primary");
        btnQuizTab.classList.add("active");
        btnBrowseTab.classList.replace("btn-primary", "btn-outline-primary");
        btnBrowseTab.classList.remove("active");
        quizSection.classList.remove("d-none");
        browseSection.classList.add("d-none");
      });

      btnBrowseTab.addEventListener("click", () => {
        btnBrowseTab.classList.replace("btn-outline-primary", "btn-primary");
        btnBrowseTab.classList.add("active");
        btnQuizTab.classList.replace("btn-primary", "btn-outline-primary");
        btnQuizTab.classList.remove("active");
        browseSection.classList.remove("d-none");
        quizSection.classList.add("d-none");
      });
    }

    renderBrowseGrid();
    renderQuizQuestion();
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", initVocabularyPage);
    } else {
      initVocabularyPage();
    }
  }

  const exported = {
    filterVocabularyWords: filterVocabularyWords,
    badgeClassForStatus: badgeClassForStatus,
  };

  if (typeof window !== "undefined") {
    window.VocabularyPractice = exported;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = exported;
  }
})();
