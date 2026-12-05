(() => {
  const form = document.getElementById("situationalQuiz");
  const results = document.getElementById("quizResults");
  const status = document.getElementById("quizStatus");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const answers = [...new FormData(form)].map(([question_id, option_id]) => ({ question_id, option_id }));
    const response = await fetch("/api/situational-judgement/grade", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": document.querySelector('meta[name="csrf-token"]')?.content || "" },
      body: JSON.stringify({ answers })
    });
    const payload = await response.json();
    if (!response.ok) {
      status.textContent = payload.message || "Unable to grade this quiz.";
      status.className = "alert alert-danger";
      return;
    }
    results.replaceChildren();
    const heading = document.createElement("h2");
    heading.className = "h4";
    heading.textContent = "Your competency summary";
    results.append(heading);
    const summary = document.createElement("div");
    summary.className = "row g-2 mb-4";
    Object.entries(payload.competencies).forEach(([name, score]) => {
      const col = document.createElement("div");
      col.className = "col-sm-6";
      const card = document.createElement("div");
      card.className = "border rounded p-3 h-100";
      card.textContent = `${name}: ${score.percent}% (${score.score}/${score.max_score})`;
      col.append(card); summary.append(col);
    });
    results.append(summary);
    const advice = document.createElement("p");
    advice.textContent = `Strengths: ${payload.strengths.join(", ") || "Keep practicing across all competencies."} · Areas to improve: ${payload.areas_to_improve.join(", ") || "None identified in this attempt."}`;
    results.append(advice);
    const reviewTitle = document.createElement("h2");
    reviewTitle.className = "h4 mt-4";
    reviewTitle.textContent = "Answer review";
    results.append(reviewTitle);
    payload.results.forEach((item, index) => {
      const article = document.createElement("article");
      article.className = "border rounded p-3 mb-2";
      const title = document.createElement("h3");
      title.className = "h6";
      title.textContent = `${index + 1}. ${item.competency} — ${item.is_best ? "Best response" : `Score ${item.score}/2`}`;
      const chosen = document.createElement("p"); chosen.textContent = `Your response: ${item.selected_text}`;
      const best = document.createElement("p"); best.textContent = `Best answer: ${item.best_answer}`;
      const explanation = document.createElement("p"); explanation.className = "mb-0 text-muted"; explanation.textContent = item.explanation;
      article.append(title, chosen, best, explanation); results.append(article);
    });
    form.querySelectorAll("input, button").forEach((control) => { control.disabled = true; });
  });
})();
