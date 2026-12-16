document.addEventListener("DOMContentLoaded", () => {
    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    const badge = document.getElementById("ossProgressBadge");
    const bar = document.getElementById("ossProgressBar");

    document.querySelectorAll(".oss-checklist-checkbox").forEach((cb) => {
        cb.addEventListener("change", async () => {
            const itemId = cb.getAttribute("data-item-id");
            const completed = Boolean(cb.checked);
            const labelSpan = cb.closest("label")?.querySelector("span");
            if (labelSpan) {
                labelSpan.classList.toggle("text-decoration-line-through", completed);
                labelSpan.classList.toggle("text-muted", completed);
            }

            try {
                const resp = await fetch("/api/open-source-starter/checklist", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                    },
                    body: JSON.stringify({ item_id: itemId, completed }),
                });
                const data = await resp.json();
                if (resp.ok && data.success && data.guide) {
                    const g = data.guide;
                    if (badge) {
                        badge.textContent = `${g.completed_count} / ${g.total_count} Completed (${g.progress_percent}%)`;
                    }
                    if (bar) {
                        bar.style.width = `${g.progress_percent}%`;
                    }
                    (g.steps || []).forEach((s) => {
                        const counter = document.querySelector(`.step-progress-count[data-step-id="${s.id}"]`);
                        if (counter) {
                            counter.textContent = `${s.completed_count}/${s.total_count}`;
                        }
                    });
                }
            } catch (err) {
                console.debug("Checklist save failed:", err);
            }
        });
    });

    document.querySelectorAll(".btn-copy-oss-template").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const targetId = btn.getAttribute("data-target-id");
            const targetEl = targetId ? document.getElementById(targetId) : null;
            const text = targetEl ? targetEl.textContent.trim() : "";
            if (!text) return;

            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(text);
                } else {
                    const tmp = document.createElement("textarea");
                    tmp.value = text;
                    document.body.appendChild(tmp);
                    tmp.select();
                    document.execCommand("copy");
                    document.body.removeChild(tmp);
                }
                const orig = btn.innerHTML;
                btn.innerHTML = '<i class="fa-solid fa-check me-1"></i> Copied!';
                btn.classList.replace("btn-outline-primary", "btn-success");
                setTimeout(() => {
                    btn.innerHTML = orig;
                    btn.classList.replace("btn-success", "btn-outline-primary");
                }, 1500);
            } catch (err) {
                console.debug("Copy failed:", err);
            }
        });
    });
});
