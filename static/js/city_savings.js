(function () {
  "use strict";

  function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function formatInr(amount) {
    var num = Number(amount || 0);
    var prefix = num < 0 ? "-₹" : "₹";
    return prefix + Math.abs(Math.round(num)).toLocaleString("en-IN");
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderEstimateResult(estimate, allCities) {
    var resultCard = document.getElementById("citySavingsResultCard");
    var alertBox = document.getElementById("citySavingsAlert");
    if (alertBox) alertBox.classList.add("d-none");
    if (!resultCard || !estimate) return;

    document.getElementById("resCityName").textContent = estimate.city_name + " (Approximate)";
    document.getElementById("resMonthlySavings").textContent = formatInr(estimate.estimated_monthly_savings_inr) + " / month";
    document.getElementById("resMonthlySavings").className =
      "h3 fw-bold mb-1 " + (estimate.is_deficit ? "text-danger" : "text-success");
    document.getElementById("resAnnualSavings").textContent =
      "Approx. annual savings: " + formatInr(estimate.estimated_annual_savings_inr) + " (" + estimate.savings_rate_pct + "% of in-hand pay)";
    document.getElementById("resInHandDisplay").textContent = formatInr(estimate.monthly_in_hand_inr);
    document.getElementById("resRentDisplay").textContent = "~" + formatInr(estimate.estimated_rent_inr);
    document.getElementById("resFoodDisplay").textContent = "~" + formatInr(estimate.food_and_groceries_inr);
    document.getElementById("resCommuteDisplay").textContent = "~" + formatInr(estimate.commute_and_utilities_inr);
    document.getElementById("resMiscDisplay").textContent = "~" + formatInr(estimate.miscellaneous_inr);
    document.getElementById("resTotalCostDisplay").textContent = "~" + formatInr(estimate.estimated_monthly_cost_inr);
    document.getElementById("resCityNotes").textContent = estimate.city_notes || "";
    document.getElementById("resLastReviewed").textContent = "Last reviewed: " + estimate.last_reviewed;

    var tbody = document.getElementById("cityComparisonTbody");
    if (tbody && Array.isArray(allCities)) {
      tbody.innerHTML = allCities
        .map(function (row) {
          var highlight = row.city_id === estimate.city_id ? ' class="table-primary"' : "";
          var savClass = row.is_deficit ? "text-danger fw-bold" : "text-success fw-bold";
          return (
            "<tr" +
            highlight +
            ">" +
            "<td>" +
            escapeHtml(row.city_name) +
            "</td>" +
            "<td>~" +
            formatInr(row.estimated_rent_inr) +
            "</td>" +
            "<td>~" +
            formatInr(row.estimated_monthly_cost_inr) +
            "</td>" +
            '<td class="' +
            savClass +
            '">~' +
            formatInr(row.estimated_monthly_savings_inr) +
            "</td>" +
            "</tr>"
          );
        })
        .join("");
    }

    resultCard.classList.remove("d-none");
  }

  function showErrorAlert(message) {
    var resultCard = document.getElementById("citySavingsResultCard");
    var alertBox = document.getElementById("citySavingsAlert");
    if (resultCard) resultCard.classList.add("d-none");
    if (alertBox) {
      alertBox.textContent = message;
      alertBox.classList.remove("d-none");
    }
  }

  async function calculateSavings() {
    var citySelect = document.getElementById("citySavingsSelect");
    var customCityInput = document.getElementById("customCityInput");
    var inHandInput = document.getElementById("monthlyInHandInput");
    var btn = document.getElementById("btnEstimateCitySavings");

    var customCity = customCityInput ? customCityInput.value.trim() : "";
    var selectedCity = customCity || (citySelect ? citySelect.value : "");
    var monthlyInHand = inHandInput ? inHandInput.value.trim() : "";

    var headers = { "Content-Type": "application/json" };
    var csrfToken = getCsrfToken();
    if (csrfToken) headers["X-CSRFToken"] = csrfToken;

    if (btn) btn.disabled = true;
    try {
      var res = await fetch("/api/city-savings/estimate", {
        method: "POST",
        headers: headers,
        body: JSON.stringify({
          city: selectedCity,
          monthly_in_hand: monthlyInHand,
        }),
      });
      var data = await res.json();
      if (data && data.success && data.estimate) {
        renderEstimateResult(data.estimate, data.all_cities);
      } else {
        showErrorAlert((data && data.error) || "Could not estimate monthly savings for this city.");
      }
    } catch (err) {
      showErrorAlert("Network error calculating monthly savings.");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function init() {
    var form = document.getElementById("citySavingsForm");
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        calculateSavings();
      });
      calculateSavings();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
