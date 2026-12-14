document.addEventListener("DOMContentLoaded", () => {
    const initialDataEl = document.getElementById("initialFlashcardDeckData");
    let deckState = initialDataEl ? JSON.parse(initialDataEl.textContent) : { cards: [], summary: {} };
    let currentIndex = 0;
    let isFlipped = false;

    // Session telemetry
    let sessionReviewedCount = 0;
    let sessionMasteredCount = 0;
    let sessionNeedsReviewCount = 0;

    const cardRegion = document.getElementById("flashcardInteractiveRegion");
    const flipBtn = document.getElementById("btnFlipFlashcard");
    const prevBtn = document.getElementById("btnPrevCard");
    const nextBtn = document.getElementById("btnNextCard");
    const needsReviewBtn = document.getElementById("btnMarkNeedsReview");
    const masteredBtn = document.getElementById("btnMarkMastered");
    const resetBtn = document.getElementById("btnResetFlashcards");
    const needsReviewFilterChk = document.getElementById("filterNeedsReviewOnly");

    const sessionSummaryCard = document.getElementById("sessionScoreSummaryCard");
    const sessionSummaryText = document.getElementById("sessionScoreSummaryText");
    const restartSessionBtn = document.getElementById("btnRestartSession");

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function updateSummaryStats(summary) {
        if (!summary) return;
        document.getElementById("statMasteryPct").textContent = `${summary.mastery_pct ?? 0}%`;
        document.getElementById("statMasteredCount").textContent = String(summary.mastered ?? 0);
        document.getElementById("statNeedsReviewCount").textContent = String(summary.needs_review ?? 0);
        document.getElementById("statSessionReviewed").textContent = String(sessionReviewedCount);
    }

    function setFlipped(flipped) {
        isFlipped = Boolean(flipped);
        const frontView = document.getElementById("flashcardFrontView");
        const backView = document.getElementById("flashcardBackView");
        const sideIndicator = document.getElementById("cardSideIndicator");

        if (frontView) frontView.classList.toggle("d-none", isFlipped);
        if (backView) backView.classList.toggle("d-none", !isFlipped);
        if (sideIndicator) {
            sideIndicator.textContent = isFlipped
                ? "Answer (Rate Mastery Below)"
                : "Question (Press Space to Flip)";
        }
        if (cardRegion) {
            cardRegion.setAttribute("aria-pressed", isFlipped ? "true" : "false");
        }
    }

    function renderCurrentCard() {
        const cards = deckState.cards || [];
        const posLabel = document.getElementById("cardPositionLabel");
        const masteryBadge = document.getElementById("cardMasteryBadge");
        const subjectBadge = document.getElementById("cardSubjectBadge");
        const questionEl = document.getElementById("flashcardQuestionText");
        const answerEl = document.getElementById("flashcardAnswerText");
        const tipBox = document.getElementById("flashcardTipBox");

        setFlipped(false);

        if (!cards.length) {
            if (posLabel) posLabel.textContent = "0 cards in current filter";
            if (questionEl) {
                questionEl.textContent =
                    "No flashcards match this filter. Uncheck 'Needs Review Only' or switch subject.";
            }
            if (answerEl) answerEl.textContent = "";
            if (tipBox) tipBox.textContent = "";
            return;
        }

        if (currentIndex >= cards.length) currentIndex = 0;
        if (currentIndex < 0) currentIndex = cards.length - 1;

        const card = cards[currentIndex];
        if (posLabel) posLabel.textContent = `Card ${currentIndex + 1} of ${cards.length}`;
        if (subjectBadge) {
            subjectBadge.textContent = `${card.subject} • ${card.difficulty}`;
        }

        if (masteryBadge) {
            if (card.status === "mastered") {
                masteryBadge.className = "badge bg-success";
                masteryBadge.textContent = `Mastered (Streak: ${card.streak || 1})`;
            } else if (card.status === "needs_review") {
                masteryBadge.className = "badge bg-warning text-dark";
                masteryBadge.textContent = "Needs Review";
            } else {
                masteryBadge.className = "badge bg-secondary";
                masteryBadge.textContent = "New";
            }
        }

        if (questionEl) questionEl.textContent = card.question;
        if (answerEl) answerEl.textContent = card.answer;
        if (tipBox) {
            tipBox.innerHTML = `<strong>Interview Tip:</strong> ${card.interview_tip || ""}`;
        }
    }

    async function reloadDeck() {
        const activeBtn = document.querySelector(".subject-filter-btn.active");
        const subject = activeBtn ? activeBtn.dataset.subject : "ALL";
        const needsReviewOnly = needsReviewFilterChk && needsReviewFilterChk.checked ? "true" : "false";

        const resp = await fetch(
            `/api/flashcards?subject=${encodeURIComponent(subject)}&needs_review=${needsReviewOnly}`
        );
        const data = await resp.json();
        if (resp.ok && data.success) {
            deckState = data;
            currentIndex = 0;
            updateSummaryStats(data.summary);
            renderCurrentCard();
        }
    }

    async function rateCurrentCard(rating) {
        const cards = deckState.cards || [];
        if (!cards.length) return;

        const card = cards[currentIndex];
        const activeBtn = document.querySelector(".subject-filter-btn.active");
        const subjectFilter = activeBtn ? activeBtn.dataset.subject : "ALL";

        const resp = await fetch("/api/flashcards/review", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify({
                card_id: card.id,
                rating,
                subject_filter: subjectFilter,
            }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) return;

        card.status = data.card_state.status;
        card.streak = data.card_state.streak;

        sessionReviewedCount += 1;
        if (rating === "mastered") sessionMasteredCount += 1;
        if (rating === "needs_review") sessionNeedsReviewCount += 1;

        updateSummaryStats(data.summary);

        // Show session summary when the student finishes a full pass through the deck
        if (currentIndex + 1 >= cards.length && sessionSummaryCard && sessionSummaryText) {
            const accuracyPct = Math.round((sessionMasteredCount / sessionReviewedCount) * 100);
            sessionSummaryText.textContent = `You reviewed ${sessionReviewedCount} card(s) this session: ${sessionMasteredCount} Mastered (${accuracyPct}% recall) and ${sessionNeedsReviewCount} flagged for Needs Review.`;
            sessionSummaryCard.classList.remove("d-none");
        }

        currentIndex = (currentIndex + 1) % cards.length;
        renderCurrentCard();
    }

    if (cardRegion) {
        cardRegion.addEventListener("click", (e) => {
            if (e.target.closest("button")) return;
            setFlipped(!isFlipped);
        });
        cardRegion.addEventListener("keydown", (e) => {
            if (e.key === " " || e.key === "Enter") {
                e.preventDefault();
                setFlipped(!isFlipped);
            }
        });
    }

    if (flipBtn) {
        flipBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            setFlipped(!isFlipped);
        });
    }

    if (prevBtn) {
        prevBtn.addEventListener("click", () => {
            currentIndex -= 1;
            renderCurrentCard();
        });
    }

    if (nextBtn) {
        nextBtn.addEventListener("click", () => {
            currentIndex += 1;
            renderCurrentCard();
        });
    }

    if (needsReviewBtn) {
        needsReviewBtn.addEventListener("click", () => rateCurrentCard("needs_review"));
    }

    if (masteredBtn) {
        masteredBtn.addEventListener("click", () => rateCurrentCard("mastered"));
    }

    // Global keyboard shortcuts when not typing in an input field
    document.addEventListener("keydown", (e) => {
        if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
            return;
        }
        if (e.key === "1") {
            e.preventDefault();
            rateCurrentCard("needs_review");
        } else if (e.key === "2") {
            e.preventDefault();
            rateCurrentCard("mastered");
        } else if (e.key === "ArrowRight") {
            currentIndex += 1;
            renderCurrentCard();
        } else if (e.key === "ArrowLeft") {
            currentIndex -= 1;
            renderCurrentCard();
        }
    });

    document.querySelectorAll(".subject-filter-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            document.querySelectorAll(".subject-filter-btn").forEach((b) => {
                b.classList.remove("active", "btn-primary");
                b.classList.add("btn-outline-primary");
            });
            btn.classList.remove("btn-outline-primary");
            btn.classList.add("active", "btn-primary");
            await reloadDeck();
        });
    });

    if (needsReviewFilterChk) {
        needsReviewFilterChk.addEventListener("change", reloadDeck);
    }

    if (resetBtn) {
        resetBtn.addEventListener("click", async () => {
            const activeBtn = document.querySelector(".subject-filter-btn.active");
            const subjectFilter = activeBtn ? activeBtn.dataset.subject : "ALL";
            await fetch("/api/flashcards/reset", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify({ subject_filter: subjectFilter }),
            });
            sessionReviewedCount = 0;
            sessionMasteredCount = 0;
            sessionNeedsReviewCount = 0;
            if (sessionSummaryCard) sessionSummaryCard.classList.add("d-none");
            await reloadDeck();
        });
    }

    if (restartSessionBtn) {
        restartSessionBtn.addEventListener("click", () => {
            sessionReviewedCount = 0;
            sessionMasteredCount = 0;
            sessionNeedsReviewCount = 0;
            updateSummaryStats(deckState.summary);
            if (sessionSummaryCard) sessionSummaryCard.classList.add("d-none");
            currentIndex = 0;
            renderCurrentCard();
        });
    }

    updateSummaryStats(deckState.summary);
    renderCurrentCard();
});
