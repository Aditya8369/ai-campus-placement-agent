import { describe, expect, it } from "vitest";

import {
  JD_MAX_CHARS,
  analyzeJdLength,
  trimJdHead,
  trimJdHeadAndTail,
} from "../../../static/js/modules/jd_limit.js";
import {
  analyzeTranscriptDelivery,
  formatFillerBreakdown,
} from "../../../static/js/modules/speech_metrics.js";
import {
  announceCopyStatus,
  escapeHtml,
  extractPlainText,
} from "../../../static/js/modules/utils.js";

describe("jd_limit utilities", () => {
  it("detects length boundaries and truncates at sentence boundaries", () => {
    expect(analyzeJdLength("hello", 10)).toEqual({
      length: 5,
      limit: 10,
      isOverLimit: false,
      ignoredChars: 0,
    });
    expect(analyzeJdLength("x".repeat(JD_MAX_CHARS + 50)).ignoredChars).toBe(50);

    const text = "Sentence one covers SQL. Sentence two covers distributed caching and queues. Tail sentence.";
    const head = trimJdHead(text, 78);
    expect(head.wasTruncated).toBe(true);
    expect(head.finalLength).toBeLessThanOrEqual(78);

    const headTail = trimJdHeadAndTail("START." + "a".repeat(200) + ".END", 60);
    expect(headTail.wasTruncated).toBe(true);
    expect(headTail.strategy).toBe("head_tail");
    expect(headTail.text).toContain("\n...\n");
  });
});

describe("speech_metrics transcript delivery analysis", () => {
  it("handles empty input, computes WPM, detects fillers and pauses", () => {
    const empty = analyzeTranscriptDelivery("", 0);
    expect(empty.wordCount).toBe(0);
    expect(empty.wpm).toBe(0);
    expect(empty.fillerCount).toBe(0);

    const sample = "Um I basically designed the API... and you know scaled it cleanly.";
    const metrics = analyzeTranscriptDelivery(sample, 12, 1);
    expect(metrics.wordCount).toBe(12);
    expect(metrics.wpm).toBe(60);
    expect(metrics.fillerBreakdown).toMatchObject({ um: 1, basically: 1, "you know": 1 });
    expect(metrics.fillerCount).toBe(3);
    expect(metrics.longPauseCount).toBe(2);
    expect(formatFillerBreakdown({ um: 2, like: 1 })).toBe("um (2), like (1)");
    expect(formatFillerBreakdown({})).toBe("Clean speech");
  });
});

describe("utils helpers with jsdom DOM", () => {
  it("escapes HTML and extracts plain text excluding badges and buttons", () => {
    expect(escapeHtml('<img onerror="alert(1)">')).toBe("&lt;img onerror=&quot;alert(1)&quot;&gt;");

    document.body.innerHTML = `
      <div id="suggestionCard">
        <span class="badge">Important</span>
        Build an automated test suite.
        <button type="button">Copy</button>
      </div>
    `;
    const card = document.getElementById("suggestionCard");
    expect(extractPlainText(card)).toBe("Build an automated test suite.");

    announceCopyStatus("Copied answer draft", document);
    const region = document.getElementById("copySrLiveRegion");
    expect(region).not.toBeNull();
    expect(region.textContent).toBe("Copied answer draft");
  });
});
