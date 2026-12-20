import { describe, expect, it } from "vitest";

import {
  buildTaxSlabBoundariesText,
  formatInr,
  normalizeCtcPayload,
  validateCtcPayload,
} from "../../../static/js/modules/ctc_formatters.js";

describe("ctc_formatters pure utilities", () => {
  it("formats INR values with en-IN grouping and safe non-finite fallback", () => {
    expect(formatInr(1200000)).toBe("12,00,000");
    expect(formatInr(0)).toBe("0");
    expect(formatInr(12500.5, 2)).toBe("12,500.50");
    expect(formatInr(NaN)).toBe("0");
    expect(formatInr(undefined, 2)).toBe("0.00");
  });

  it("builds tax slab range summary strings including open-ended top bracket", () => {
    const slabs = [
      { upper_limit_inr: 300000, rate_pct: 0 },
      { upper_limit_inr: 700000, rate_pct: 5 },
      { upper_limit_inr: null, rate_pct: 30 },
    ];
    expect(buildTaxSlabBoundariesText(slabs)).toBe(
      "Up to ₹3,00,000: 0%; ₹3,00,001-₹7,00,000: 5%; Above ₹7,00,000: 30%"
    );
    expect(buildTaxSlabBoundariesText([])).toBe("");
    expect(buildTaxSlabBoundariesText(null)).toBe("");
  });

  it("normalizes payload defaults and validates numeric bounds", () => {
    const defaults = normalizeCtcPayload({});
    expect(defaults.company_name).toBe("Target Employer");
    expect(defaults.ctc_lpa).toBe(12.0);
    expect(defaults.pf_mode).toBe("twelve_pct_basic");
    expect(validateCtcPayload(defaults).valid).toBe(true);

    const invalid = normalizeCtcPayload({
      ctc_lpa: -5,
      joining_bonus_lpa: 10,
      variable_pct: 95,
      basic_pct: 5,
      professional_tax_monthly: 6000,
    });
    const result = validateCtcPayload(invalid);
    expect(result.valid).toBe(false);
    expect(result.errors.length).toBe(5);
  });
});
