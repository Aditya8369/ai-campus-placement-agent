import { describe, expect, it } from "vitest";

import {
  MAX_SCREENING_SECONDS,
  computeQuestionProgressPct,
  countWords,
  evaluateChecklistReadiness,
  formatMmSs,
  formatWordCountLabel,
  stepCountdown,
} from "../../../static/js/modules/screening_timer.js";

describe("screening_timer helpers", () => {
  it("formats MM:SS cleanly including boundaries and invalid numbers", () => {
    expect(formatMmSs(300)).toBe("05:00");
    expect(formatMmSs(65)).toBe("01:05");
    expect(formatMmSs(59.9)).toBe("00:59");
    expect(formatMmSs(0)).toBe("00:00");
    expect(formatMmSs(-15)).toBe("00:00");
    expect(formatMmSs(NaN)).toBe("00:00");
    expect(formatMmSs(Infinity)).toBe("00:00");
  });

  it("advances countdown timer state and flags expiration at 0", () => {
    const start = stepCountdown(0, MAX_SCREENING_SECONDS, 1);
    expect(start).toEqual({
      elapsedSeconds: 1,
      secondsLeft: 299,
      formattedTime: "04:59",
      expired: false,
    });

    const atEnd = stepCountdown(299, MAX_SCREENING_SECONDS, 1);
    expect(atEnd).toEqual({
      elapsedSeconds: 300,
      secondsLeft: 0,
      formattedTime: "00:00",
      expired: true,
    });

    const pastEnd = stepCountdown(305, MAX_SCREENING_SECONDS, 5);
    expect(pastEnd.secondsLeft).toBe(0);
    expect(pastEnd.expired).toBe(true);
  });

  it("counts words and formats labels accurately", () => {
    expect(countWords("")).toBe(0);
    expect(countWords("   \n\t  ")).toBe(0);
    expect(countWords(null)).toBe(0);
    expect(countWords("Available immediately.")).toBe(2);
    expect(countWords("Multiple   spaces\nand newlines")).toBe(4);

    expect(formatWordCountLabel(0)).toBe("0 words");
    expect(formatWordCountLabel(1)).toBe("1 word");
    expect(formatWordCountLabel(42)).toBe("42 words");
    expect(formatWordCountLabel(-3)).toBe("0 words");
  });

  it("computes bounded question progress percentage and checklist readiness", () => {
    expect(computeQuestionProgressPct(0, 0)).toBe(0);
    expect(computeQuestionProgressPct(0, 7)).toBe(14);
    expect(computeQuestionProgressPct(6, 7)).toBe(100);
    expect(computeQuestionProgressPct(99, 7)).toBe(100);

    expect(evaluateChecklistReadiness(["quiet", "mic"], 4)).toEqual({
      checkedCount: 2,
      totalCount: 4,
      isReady: false,
    });
    expect(evaluateChecklistReadiness(["quiet", "mic", "mic", "notes", "net"], 4)).toEqual({
      checkedCount: 4,
      totalCount: 4,
      isReady: true,
    });
    expect(evaluateChecklistReadiness([], 0).isReady).toBe(false);
  });
});
