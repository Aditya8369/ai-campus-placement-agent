/**
 * Pure Grade Scale Conversion & Validation Logic (#1148, #2321)
 * Zero DOM dependencies — importable directly in Vitest and browser modules.
 */

export const SCALE_META = {
  cgpa_10: { label: "10-point CGPA", min: 0, max: 10 },
  percentage: { label: "Percentage (%)", min: 0, max: 100 },
  gpa_4: { label: "4.0 GPA", min: 0, max: 4 },
};

/**
 * Rounds a number to 2 decimal places safely.
 * @param {number} n
 * @returns {number}
 */
export function round2(n) {
  return Math.round((n + Number.EPSILON) * 100) / 100;
}

/**
 * Validates and converts a grade across 10-pt CGPA, percentage, and 4.0 GPA.
 * @param {string|number|null|undefined} rawVal
 * @param {string} scale
 * @param {string|number|null|undefined} [rawMult]
 */
export function convertGradeValues(rawVal, scale, rawMult) {
  const scaleMeta = SCALE_META[scale];
  if (!scaleMeta) {
    return { error: `Unsupported grade scale '${scale}'.` };
  }

  if (rawVal === "" || rawVal === null || rawVal === undefined) {
    return { error: `Please enter a value for ${scaleMeta.label}.` };
  }
  const val = Number(typeof rawVal === "string" ? rawVal.trim() : rawVal);
  if (typeof rawVal === "string" && rawVal.trim() === "") {
    return { error: `Please enter a value for ${scaleMeta.label}.` };
  }
  if (!Number.isFinite(val)) {
    return { error: `${scaleMeta.label} must be a valid number.` };
  }
  if (val < scaleMeta.min || val > scaleMeta.max) {
    return { error: `${scaleMeta.label} must be between ${scaleMeta.min} and ${scaleMeta.max}.` };
  }

  const mult =
    rawMult === "" || rawMult === null || rawMult === undefined || (typeof rawMult === "string" && rawMult.trim() === "")
      ? 9.5
      : Number(rawMult);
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

/**
 * Formats converted grade values into UI display strings.
 * @param {{cgpa10: number, pct: number, gpa4: number}} res
 */
export function formatGradeOutputs(res) {
  if (!res || res.error) {
    return {
      cgpa10Text: "—",
      percentageText: "—",
      gpa4Text: "—",
    };
  }
  return {
    cgpa10Text: `${res.cgpa10.toFixed(2)} / 10`,
    percentageText: `${res.pct.toFixed(2)}%`,
    gpa4Text: `${res.gpa4.toFixed(2)} / 4.0`,
  };
}
