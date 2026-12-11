(() => {
  const root = document.querySelector("[data-analysis-id]");
  if (!root) return;
  const analysisId = root.dataset.analysisId;
  const status = document.getElementById("ratingStatus");

  async function post(path, body) {
    const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify(body)
    });
    const payload = await response.json();
    if (!response.ok || !payload.success) throw new Error(payload.message || "Could not save ratings.");
    return payload;
  }

  root.querySelectorAll(".confidence-rating").forEach((radio) => {
    radio.addEventListener("change", async () => {
      const card = radio.closest("[data-skill-key]");
      try {
        status.textContent = "Saving rating…";
        await post("/api/skill-confidence/rating", {
          analysis_id: analysisId,
          skill: card.dataset.skillKey,
          rating: Number(radio.value)
        });
        window.location.reload();
      } catch (error) {
        status.textContent = error.message;
      }
    });
  });

  document.getElementById("ratingImportFile")?.addEventListener("change", async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    try {
      const data = JSON.parse(await file.text());
      status.textContent = "Restoring ratings…";
      const result = await post("/api/skill-confidence/import", { analysis_id: analysisId, data });
      status.textContent = `Restored ${result.imported} skill ratings.`;
      window.location.reload();
    } catch (error) {
      status.textContent = error instanceof SyntaxError ? "The selected file is not valid JSON." : error.message;
    }
  });
})();
