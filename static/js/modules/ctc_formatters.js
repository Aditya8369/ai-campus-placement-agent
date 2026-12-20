/**
 * Pure CTC Salary Formatting & Input Validation Helpers (#2321)
 * Zero DOM dependencies — shared by `ctc_calculator.js` and Vitest tests.
 */

/**
 * Formats an INR currency figure in `en-IN` grouping with fixed decimals.
 * @param {number|string} val
 * @param {number} [decimals=0]
 * @returns {string}
 */
export function formatInr(val, decimals = 0) {
  const num = Number(val);
  const safeVal = Number.isFinite(num) ? num : 0;
  const safeDecimals = Math.max(0, Math.min(6, Math.floor(Number(decimals) || 0)));
  return safeVal.toLocaleString("en-IN", {
    minimumFractionDigits: safeDecimals,
    maximumFractionDigits: safeDecimals,
  });
}

/**
 * Formats progressive tax slab definitions into readable range summaries.
 * @param {Array<{upper_limit_inr: number|null, rate_pct: number}>} slabs
 * @returns {string}
 */
export function buildTaxSlabBoundariesText(slabs) {
  if (!Array.isArray(slabs) || slabs.length === 0) {
    return "";
  }
  let previousLimit = 0;
  return slabs
    .map((slab) => {
      const upper = slab && slab.upper_limit_inr !== undefined ? slab.upper_limit_inr : null;
      const ratePct = Number(slab?.rate_pct || 0);
      let range;
      if (upper === null) {
        range = `Above \u20B9${formatInr(previousLimit)}`;
      } else if (previousLimit === 0) {
        range = `Up to \u20B9${formatInr(upper)}`;
      } else {
        range = `\u20B9${formatInr(previousLimit + 1)}-\u20B9${formatInr(upper)}`;
      }
      if (upper !== null && Number.isFinite(Number(upper))) {
        previousLimit = Number(upper);
      }
      return `${range}: ${ratePct}%`;
    })
    .join("; ");
}

/**
 * Normalizes raw CTC form values into a clean API payload.
 * @param {Record<string, any>} raw
 * @param {string} [format]
 */
export function normalizeCtcPayload(raw = {}, format) {
  const numOr = (v, fallback) => {
    const parsed = parseFloat(v);
    return Number.isFinite(parsed) ? parsed : fallback;
  };
  return {
    company_name: String(raw.company_name || "Target Employer").trim() || "Target Employer",
    ctc_lpa: numOr(raw.ctc_lpa, 12.0),
    joining_bonus_lpa: numOr(raw.joining_bonus_lpa, 0),
    variable_pct: numOr(raw.variable_pct, 10),
    basic_pct: numOr(raw.basic_pct, 50),
    pf_mode: String(raw.pf_mode || "twelve_pct_basic").trim() || "twelve_pct_basic",
    professional_tax_monthly: numOr(raw.professional_tax_monthly, 200),
    financial_year: String(raw.financial_year || "FY 2025-26").trim() || "FY 2025-26",
    ...(format ? { format } : {}),
  };
}

/**
 * Validates numeric CTC calculation boundaries before network submission.
 * @param {Record<string, any>} payload
 * @returns {{valid: boolean, errors: string[]}}
 */
export function validateCtcPayload(payload) {
  const errors = [];
  if (!Number.isFinite(payload.ctc_lpa) || payload.ctc_lpa <= 0 || payload.ctc_lpa > 500) {
    errors.push("Total CTC (LPA) must be between 0.1 and 500.");
  }
  if (!Number.isFinite(payload.joining_bonus_lpa) || payload.joining_bonus_lpa < 0 || payload.joining_bonus_lpa > payload.ctc_lpa) {
    errors.push("Joining bonus cannot be negative or exceed Total CTC.");
  }
  if (!Number.isFinite(payload.variable_pct) || payload.variable_pct < 0 || payload.variable_pct > 80) {
    errors.push("Variable pay percentage must be between 0% and 80%.");
  }
  if (!Number.isFinite(payload.basic_pct) || payload.basic_pct < 10 || payload.basic_pct > 100) {
    errors.push("Basic pay percentage must be between 10% and 100%.");
  }
  if (!Number.isFinite(payload.professional_tax_monthly) || payload.professional_tax_monthly < 0 || payload.professional_tax_monthly > 5000) {
    errors.push("Monthly professional tax must be between 0 and 5000.");
  }
  return { valid: errors.length === 0, errors };
}
