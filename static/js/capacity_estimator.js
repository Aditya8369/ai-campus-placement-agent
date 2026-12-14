document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("capacityEstimatorForm");
    const alertBanner = document.getElementById("capAlertBanner");
    const exportBtn = document.getElementById("btnExportCapacityMd");

    const PRESETS = {
        url_shortener: {
            system_name: "Distributed URL Shortener & Analytics",
            dau_millions: 10.0,
            writes_per_user_per_day: 1.0,
            read_to_write_ratio: 100.0,
            peak_multiplier: 3.0,
            metadata_payload_kb: 1.0,
            media_attachment_mb: 0.0,
            replication_factor: 3,
            cache_hot_percent: 20.0,
        },
        social_feed: {
            system_name: "Photo & Social Media Timeline Service",
            dau_millions: 25.0,
            writes_per_user_per_day: 2.0,
            read_to_write_ratio: 40.0,
            peak_multiplier: 3.5,
            metadata_payload_kb: 2.0,
            media_attachment_mb: 1.5,
            replication_factor: 3,
            cache_hot_percent: 20.0,
        },
    };

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute("content") : "";
    }

    function showBanner(type, message) {
        if (!alertBanner) return;
        alertBanner.className = `alert alert-${type}`;
        alertBanner.textContent = message;
    }

    function collectPayload() {
        const formData = new FormData(form);
        return Object.fromEntries(formData.entries());
    }

    function renderEstimate(est) {
        if (!est) return;
        const q = est.qps;
        const st = est.storage;
        const bw = est.bandwidth;
        const ca = est.cache;

        document.getElementById("kpiPeakQps").textContent = `${Math.round(q.peak_read_qps).toLocaleString()} / ${Math.round(
            q.peak_write_qps
        ).toLocaleString()}`;
        document.getElementById("kpiAvgQpsSub").textContent = `Avg: ${Math.round(
            q.avg_read_qps
        ).toLocaleString()} R / ${Math.round(q.avg_write_qps).toLocaleString()} W req/s`;

        document.getElementById("kpiFiveYrStorage").textContent = st.five_year_replicated;
        document.getElementById("kpiDailyStorageSub").textContent = `Daily raw: ${st.daily_raw}`;

        document.getElementById("kpiPeakBandwidth").textContent = bw.peak_read_bandwidth;
        document.getElementById("kpiWriteBwSub").textContent = `Peak Write: ${bw.peak_write_bandwidth}`;

        document.getElementById("kpiCacheRam").textContent = ca.recommended_cache_ram;
    }

    async function recalculate() {
        const resp = await fetch("/api/capacity-estimator/calculate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
            },
            body: JSON.stringify(collectPayload()),
        });
        const data = await resp.json();
        if (!resp.ok || !data.success) {
            showBanner("danger", data.message || "Could not calculate capacity estimate.");
            return;
        }
        if (alertBanner) alertBanner.classList.add("d-none");
        renderEstimate(data.estimate);
    }

    document.querySelectorAll(".cap-preset-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const p = PRESETS[btn.dataset.preset];
            if (!p) return;
            document.getElementById("capSystemName").value = p.system_name;
            document.getElementById("capDauMillions").value = p.dau_millions;
            document.getElementById("capWritesPerUser").value = p.writes_per_user_per_day;
            document.getElementById("capReadWriteRatio").value = p.read_to_write_ratio;
            document.getElementById("capPeakMultiplier").value = p.peak_multiplier;
            document.getElementById("capMetadataKb").value = p.metadata_payload_kb;
            document.getElementById("capMediaMb").value = p.media_attachment_mb;
            document.getElementById("capReplication").value = p.replication_factor;
            document.getElementById("capCacheHotPct").value = p.cache_hot_percent;
            await recalculate();
        });
    });

    if (form) {
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            await recalculate();
        });
    }

    if (exportBtn) {
        exportBtn.addEventListener("click", async () => {
            const payload = collectPayload();
            const resp = await fetch("/api/capacity-estimator/export.md", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    ...(getCsrfToken() ? { "X-CSRFToken": getCsrfToken() } : {}),
                },
                body: JSON.stringify(payload),
            });
            if (!resp.ok) return;

            const blob = await resp.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            const slug = (payload.system_name || "System_Capacity").replace(/[^A-Za-z0-9_-]+/g, "_");
            a.href = url;
            a.download = `${slug}_Capacity_Estimate.md`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            window.URL.revokeObjectURL(url);
        });
    }
});
