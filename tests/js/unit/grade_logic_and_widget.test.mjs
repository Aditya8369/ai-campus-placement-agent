import { describe, expect, it } from "vitest";

import {
  SCALE_META,
  convertGradeValues,
  formatGradeOutputs,
  round2,
} from "../../../static/js/modules/grade_logic.js";
import { initWidget } from "../../../static/js/grade_converter.js";

describe("grade_logic validators and formatters", () => {
  it("rounds floating point numbers accurately", () => {
    expect(round2(8.345)).toBe(8.35);
    expect(round2(1.005)).toBe(1.01);
  });

  it("converts across cgpa_10, percentage, and gpa_4 with default and custom multipliers", () => {
    const fromCgpa = convertGradeValues("8.5", "cgpa_10");
    expect(fromCgpa.error).toBeUndefined();
    expect(fromCgpa.cgpa10).toBe(8.5);
    expect(fromCgpa.pct).toBe(80.75);
    expect(fromCgpa.gpa4).toBe(3.4);

    const fromPct = convertGradeValues("85", "percentage", "10");
    expect(fromPct.cgpa10).toBe(8.5);
    expect(fromPct.gpa4).toBe(3.4);

    const fromGpa4 = convertGradeValues(3.6, "gpa_4", 9.5);
    expect(fromGpa4.cgpa10).toBe(9);
    expect(fromGpa4.pct).toBe(85.5);
  });

  it("clamps converted percentage to 100 and 10-pt CGPA to 10 on high multipliers", () => {
    const cappedPct = convertGradeValues(10, "cgpa_10", 12);
    expect(cappedPct.pct).toBe(100);

    const cappedCgpa = convertGradeValues(99, "percentage", 5);
    expect(cappedCgpa.cgpa10).toBe(10);
  });

  it("rejects empty, whitespace, NaN, out-of-range, and invalid scale inputs", () => {
    expect(convertGradeValues("", "cgpa_10").error).toContain("Please enter");
    expect(convertGradeValues("   ", "gpa_4").error).toContain("Please enter");
    expect(convertGradeValues(null, "percentage").error).toContain("Please enter");
    expect(convertGradeValues("abc", "cgpa_10").error).toContain("valid number");
    expect(convertGradeValues(10.5, "cgpa_10").error).toContain("between 0 and 10");
    expect(convertGradeValues(-1, "percentage").error).toContain("between 0 and 100");
    expect(convertGradeValues(4.2, "gpa_4").error).toContain("between 0 and 4");
    expect(convertGradeValues(8, "gpa_100").error).toContain("Unsupported grade scale");
    expect(convertGradeValues(8, "cgpa_10", 25).error).toContain("multiplier must be between 1 and 20");
    expect(convertGradeValues(8, "cgpa_10", 0.5).error).toContain("multiplier must be between 1 and 20");
  });

  it("formats display strings and handles error results gracefully", () => {
    expect(formatGradeOutputs({ cgpa10: 8.5, pct: 80.75, gpa4: 3.4 })).toEqual({
      cgpa10Text: "8.50 / 10",
      percentageText: "80.75%",
      gpa4Text: "3.40 / 4.0",
    });
    expect(formatGradeOutputs({ error: "Invalid" })).toEqual({
      cgpa10Text: "—",
      percentageText: "—",
      gpa4Text: "—",
    });
    expect(Object.keys(SCALE_META)).toEqual(["cgpa_10", "percentage", "gpa_4"]);
  });
});

describe("grade_converter DOM widget integration (jsdom)", () => {
  it("synchronizes DOM outputs and error states on input events", () => {
    document.body.innerHTML = `
      <div id="widgetRoot" class="grade-converter-widget" data-target-score-id="profileScore">
        <select data-role="converter-scale">
          <option value="cgpa_10" selected>CGPA</option>
          <option value="percentage">Percent</option>
        </select>
        <input data-role="converter-value" value="8.0">
        <input data-role="converter-multiplier" value="9.5">
        <div data-role="converter-error" class="d-none"></div>
        <span data-role="out-cgpa10"></span>
        <span data-role="out-percentage"></span>
        <span data-role="out-gpa4"></span>
        <div data-role="converter-formula"></div>
        <button type="button" data-role="converter-apply">Apply</button>
      </div>
      <input id="profileScore" value="">
    `;

    const root = document.getElementById("widgetRoot");
    initWidget(root);

    expect(root.querySelector('[data-role="out-percentage"]').textContent).toBe("76.00%");
    expect(root.querySelector('[data-role="out-gpa4"]').textContent).toBe("3.20 / 4.0");
    expect(root.querySelector('[data-role="converter-apply"]').disabled).toBe(false);

    const valInput = root.querySelector('[data-role="converter-value"]');
    valInput.value = "12";
    valInput.dispatchEvent(new Event("input"));

    expect(root.querySelector('[data-role="converter-error"]').classList.contains("d-none")).toBe(false);
    expect(root.querySelector('[data-role="out-cgpa10"]').textContent).toBe("—");
    expect(root.querySelector('[data-role="converter-apply"]').disabled).toBe(true);

    valInput.value = "9.0";
    valInput.dispatchEvent(new Event("input"));
    root.querySelector('[data-role="converter-apply"]').click();
    expect(document.getElementById("profileScore").value).toBe("9.00");
  });
});
