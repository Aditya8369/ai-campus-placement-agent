/**
 * Reusable CGPA / Percentage / 4.0 GPA Converter Widget (#1148, #2321)
 * ====================================================================
 * DOM binding layer backed by pure conversion logic in `./modules/grade_logic.js`.
 */
import {
  SCALE_META,
  convertGradeValues,
  formatGradeOutputs,
} from "./modules/grade_logic.js";

export { SCALE_META, convertGradeValues, formatGradeOutputs };

export function initWidget(root) {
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
      const empty = formatGradeOutputs(res);
      if (outCgpa) outCgpa.textContent = empty.cgpa10Text;
      if (outPct) outPct.textContent = empty.percentageText;
      if (outGpa4) outGpa4.textContent = empty.gpa4Text;
      if (formulaBox) formulaBox.textContent = "Enter a valid score and multiplier to view conversion formula.";
      if (applyBtn) applyBtn.disabled = true;
      return null;
    }

    if (errorBox) {
      errorBox.textContent = "";
      errorBox.classList.add("d-none");
    }
    const formatted = formatGradeOutputs(res);
    if (outCgpa) outCgpa.textContent = formatted.cgpa10Text;
    if (outPct) outPct.textContent = formatted.percentageText;
    if (outGpa4) outGpa4.textContent = formatted.gpa4Text;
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

function bindAllGradeWidgets() {
  document.querySelectorAll(".grade-converter-widget").forEach(initWidget);
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindAllGradeWidgets);
  } else {
    bindAllGradeWidgets();
  }
}

if (typeof window !== "undefined") {
  window.GradeConverter = { convertGradeValues, formatGradeOutputs, initWidget };
}
