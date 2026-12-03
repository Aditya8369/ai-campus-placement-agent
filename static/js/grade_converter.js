/**
 * Reusable CGPA / Percentage / 4.0 GPA Converter Widget (#1148)
 * =============================================================
 * Synchronizes scale conversion, university-specific multiplier (default 9.5),
 * clear range validation messages, and transparent formula explanations.
 */
(function () {
  "use strict";

  const SCALE_META = {
    cgpa_10: { label: "10-point CGPA", min: 0, max: 10 },
    percentage: { label: "Percentage (%)", min: 0, max: 100 },
    gpa_4: { label: "4.0 GPA", min: 0, max: 4 },
  };

  function round2(n) {
    return Math.round((n + Number.EPSILON) * 100) / 100;
  }

  function convertGradeValues(rawVal, scale, rawMult) {
    const scaleMeta = SCALE_META[scale];
    if (!scaleMeta) {
      return { error: `Unsupported grade scale '${scale}'.` };
    }

    if (rawVal === "" || rawVal === null || rawVal === undefined) {
      return { error: `Please enter a value for ${scaleMeta.label}.` };
    }
    const val = Number(rawVal);
    if (!Number.isFinite(val)) {
      return { error: `${scaleMeta.label} must be a valid number.` };
    }
    if (val < scaleMeta.min || val > scaleMeta.max) {
      return { error: `${scaleMeta.label} must be between ${scaleMeta.min} and ${scaleMeta.max}.` };
    }

    const mult = rawMult === "" || rawMult === null || rawMult === undefined ? 9.5 : Number(rawMult);
    if (!Number.isFinite(mult) || mult < 1 || mult > 20) {
      return { error: "CGPA-to-percentage multiplier must be between 1 and 20 (default 9.5)." };
    }

    let cgpa10 = 0;
    let pct = 0;
    let gpa4 = 0;
    let formulaText = "";

    if (scale === "cgpa_10") {
      cgpa10 = round2(val);
      pct = Math.min(100, round2(val * mult));
      gpa4 = round2((val / 10) * 4);
      formulaText = `Percentage = min(100, ${val} × ${mult}) = ${pct.toFixed(2)}% | 4.0 GPA = (${val} / 10) × 4.0 = ${gpa4.toFixed(2)}`;
    } else if (scale === "percentage") {
      cgpa10 = Math.min(10, round2(val / mult));
      pct = round2(val);
      gpa4 = round2((cgpa10 / 10) * 4);
      formulaText = `10-pt CGPA = min(10, ${val} / ${mult}) = ${cgpa10.toFixed(2)} | 4.0 GPA = (${cgpa10.toFixed(2)} / 10) × 4.0 = ${gpa4.toFixed(2)}`;
    } else {
      const rawCgpa = (val / 4) * 10;
      cgpa10 = round2(rawCgpa);
      pct = Math.min(100, round2(rawCgpa * mult));
      gpa4 = round2(val);
      formulaText = `10-pt CGPA = (${val} / 4.0) × 10 = ${cgpa10.toFixed(2)} | Percentage = min(100, ${cgpa10.toFixed(2)} × ${mult}) = ${pct.toFixed(2)}%`;
    }

    return {
      inputValue: round2(val),
      scale,
      multiplier: mult,
      cgpa10,
      pct,
      gpa4,
      formulaText,
    };
  }

  function initWidget(root) {
    if (!root || root.dataset.converterBound === "1") return;
    root.dataset.converterBound = "1";

    const scaleSelect = root.querySelector('[data-role="converter-scale"]');
    const valueInput = root.querySelector('[data-role="converter-value"]');
    const multInput = root.querySelector('[data-role="converter-multiplier"]');
    const errorBox = root.querySelector('[data-role="converter-error"]');
    const outCgpa = root.querySelector('[data-role="out-cgpa10"]');
    const outPct = root.querySelector('[data-role="out-percentage"]');
    const outGpa4 = root.querySelector('[data-role="out-gpa4"]');
    const formulaBox = root.querySelector('[data-role="converter-formula"]');
    const applyBtn = root.querySelector('[data-role="converter-apply"]');

    function refresh() {
      const res = convertGradeValues(valueInput?.value, scaleSelect?.value || "cgpa_10", multInput?.value);
      if (res.error) {
        if (errorBox) {
          errorBox.textContent = res.error;
          errorBox.classList.remove("d-none");
        }
        if (outCgpa) outCgpa.textContent = "—";
        if (outPct) outPct.textContent = "—";
        if (outGpa4) outGpa4.textContent = "—";
        if (formulaBox) formulaBox.textContent = "Enter a valid score and multiplier to view conversion formula.";
        if (applyBtn) applyBtn.disabled = true;
        return null;
      }

      if (errorBox) {
        errorBox.textContent = "";
        errorBox.classList.add("d-none");
      }
      if (outCgpa) outCgpa.textContent = `${res.cgpa10.toFixed(2)} / 10`;
      if (outPct) outPct.textContent = `${res.pct.toFixed(2)}%`;
      if (outGpa4) outGpa4.textContent = `${res.gpa4.toFixed(2)} / 4.0`;
      if (formulaBox) formulaBox.textContent = res.formulaText;
      if (applyBtn) applyBtn.disabled = false;
      return res;
    }

    if (scaleSelect) {
      scaleSelect.addEventListener("change", () => {
        const meta = SCALE_META[scaleSelect.value] || SCALE_META.cgpa_10;
        if (valueInput) {
          valueInput.min = String(meta.min);
          valueInput.max = String(meta.max);
        }
        refresh();
      });
    }
    if (valueInput) valueInput.addEventListener("input", refresh);
    if (multInput) multInput.addEventListener("input", refresh);

    if (applyBtn) {
      applyBtn.addEventListener("click", () => {
        const res = refresh();
        if (!res) return;

        const targetScoreId = root.getAttribute("data-target-score-id");
        const targetScaleId = root.getAttribute("data-target-scale-id");
        const targetMultId = root.getAttribute("data-target-mult-id");
        const applyMode = root.getAttribute("data-apply-mode") || "converted_cgpa";

        const targetScore = targetScoreId ? document.getElementById(targetScoreId) : null;
        const targetScale = targetScaleId ? document.getElementById(targetScaleId) : null;
        const targetMult = targetMultId ? document.getElementById(targetMultId) : null;

        if (applyMode === "preserve_scale") {
          if (targetScale) targetScale.value = res.scale;
          if (targetScore) targetScore.value = res.inputValue.toFixed(2);
          if (targetMult) targetMult.value = String(res.multiplier);
        } else {
          if (targetScore) targetScore.value = res.cgpa10.toFixed(2);
        }

        if (targetScore) {
          targetScore.dispatchEvent(new Event("change", { bubbles: true }));
        }
      });
    }

    refresh();
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".grade-converter-widget").forEach(initWidget);
  });

  window.GradeConverter = { convertGradeValues, initWidget };
})();
