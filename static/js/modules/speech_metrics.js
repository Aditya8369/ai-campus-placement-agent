/**
 * Client-Side Web Speech Transcript Delivery Analyzer (#758, #1807)
 * =================================================================
 * Analyzes Web Speech API transcripts purely in the browser with zero
 * audio uploads to the server. Computes filler-word counts, speaking
 * pace (WPM), pause indicators, and gentle delivery suggestions.
 */

export const COMMON_FILLER_WORDS = [
  "um",
  "uh",
  "er",
  "ah",
  "like",
  "you know",
  "basically",
  "actually",
  "literally",
  "sort of",
  "kind of",
  "i mean",
  "right",
];

function escapeRegExp(text) {
  return String(text).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Formats non-zero filler word counts into a concise label such as
 * "um (2), you know (1)".
 * @param {Record<string, number>} fillerBreakdown
 * @returns {string}
 */
export function formatFillerBreakdown(fillerBreakdown) {
  if (!fillerBreakdown || typeof fillerBreakdown !== "object") {
    return "Clean speech";
  }
  const entries = Object.entries(fillerBreakdown)
    .filter(([, count]) => count > 0)
    .sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) {
    return "Clean speech";
  }
  return entries.map(([word, count]) => `${word} (${count})`).join(", ");
}

/**
 * Analyzes a browser-captured speech transcript for filler words and WPM pace.
 * @param {string} transcript
 * @param {number} durationSeconds
 * @param {number} [extraLongPauses=0]
 * @returns {{
 *   wordCount: number,
 *   wpm: number,
 *   fillerCount: number,
 *   fillerBreakdown: Record<string, number>,
 *   fillerSummary: string,
 *   longPauseCount: number,
 *   paceLabel: string,
 *   gentleSuggestion: string,
 *   tips: string[]
 * }}
 */
export function analyzeTranscriptDelivery(
  transcript,
  durationSeconds = 0,
  extraLongPauses = 0
) {
  const cleanText = typeof transcript === "string" ? transcript.trim() : "";
  const words = cleanText ? cleanText.split(/\s+/).filter(Boolean) : [];
  const wordCount = words.length;

  let wpm = 0;
  if (durationSeconds > 0 && wordCount > 0) {
    wpm = Math.round(wordCount / (durationSeconds / 60.0));
  }

  const lower = ` ${cleanText.toLowerCase()} `;
  const fillerBreakdown = {};
  let fillerCount = 0;

  for (const filler of COMMON_FILLER_WORDS) {
    const pattern = new RegExp(`\\b${escapeRegExp(filler)}\\b`, "g");
    const matches = lower.match(pattern);
    if (matches && matches.length > 0) {
      fillerBreakdown[filler] = matches.length;
      fillerCount += matches.length;
    }
  }

  const textPauseMatches =
    cleanText.match(/(\.{3,}|\[pause\]|\(pause\)|\(silence\)|\s-\s|--)/gi) || [];
  const longPauseCount = Math.max(0, Number(extraLongPauses) || 0) + textPauseMatches.length;

  let paceLabel = "Natural Pacing";
  if (wpm > 165) {
    paceLabel = "Slightly Fast";
  } else if (wpm > 0 && wpm < 110 && durationSeconds >= 4) {
    paceLabel = "Measured / Slow";
  }

  const tips = [];
  if (wordCount < 4) {
    tips.push(
      "Speak naturally to see your speaking pace (WPM), filler word count, and gentle delivery tips."
    );
  } else {
    if (wpm > 165) {
      tips.push(
        `Speaking briskly (${wpm} WPM) — try taking a calm breath between key points so ideas land clearly.`
      );
    } else if (wpm > 0 && wpm < 110 && durationSeconds >= 4) {
      tips.push(
        `Speaking gently at ${wpm} WPM — picking up the tempo slightly can boost vocal energy.`
      );
    } else if (wpm >= 110 && wpm <= 165) {
      tips.push(`Nice steady speaking pace (${wpm} WPM) — easy for interviewers to follow.`);
    }

    const fillerSummary = formatFillerBreakdown(fillerBreakdown);
    if (fillerCount >= 3) {
      tips.push(
        `Noticed ${fillerCount} filler words (${fillerSummary}) — pausing silently for a beat works well instead.`
      );
    } else if (fillerCount > 0) {
      tips.push(
        `Just ${fillerCount} filler word${fillerCount === 1 ? "" : "s"} (${fillerSummary}) — nice overall clarity.`
      );
    } else {
      tips.push("Clear articulation with no filler words spotted so far.");
    }

    if (longPauseCount >= 2) {
      tips.push(
        `Noticed ${longPauseCount} longer pauses — a brief phrase like "Let me walk through how..." keeps flow smooth.`
      );
    }
  }

  return {
    wordCount,
    wpm,
    fillerCount,
    fillerBreakdown,
    fillerSummary: formatFillerBreakdown(fillerBreakdown),
    longPauseCount,
    paceLabel,
    gentleSuggestion: tips[0] || "",
    tips,
  };
}
