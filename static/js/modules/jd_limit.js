/**
 * Pure Job Description Limit & Truncation Helper (#1244)
 * Shared by the analysis form UI and Node unit tests.
 */

export const JD_MAX_CHARS = 15000;
const HEAD_TAIL_SEPARATOR = "\n...\n";

/**
 * Computes live length status relative to `limit`.
 * @param {string} text
 * @param {number} [limit]
 * @returns {{length: number, limit: number, isOverLimit: boolean, ignoredChars: number}}
 */
export function analyzeJdLength(text, limit = JD_MAX_CHARS) {
  const str = typeof text === "string" ? text : String(text || "");
  const length = str.length;
  const max = Number(limit) > 0 ? Number(limit) : JD_MAX_CHARS;
  const isOverLimit = length > max;
  return {
    length,
    limit: max,
    isOverLimit,
    ignoredChars: isOverLimit ? length - max : 0,
  };
}

const SENTENCE_END_RE = /[.!?](?=\s|$)|\n+/g;

function truncateHeadAtSentence(text, limit) {
  if (text.length <= limit) {
    return { text, sentenceBoundary: false };
  }
  const candidate = text.slice(0, limit);
  const minKeep = Math.max(1, Math.floor(limit / 2));
  let lastEnd = -1;
  SENTENCE_END_RE.lastIndex = 0;
  let match;
  while ((match = SENTENCE_END_RE.exec(candidate)) !== null) {
    const endPos = match.index + match[0].length;
    if (endPos >= minKeep) {
      lastEnd = endPos;
    }
  }
  if (lastEnd > 0) {
    const trimmed = candidate.slice(0, lastEnd).trimEnd();
    if (trimmed) {
      return { text: trimmed, sentenceBoundary: true };
    }
  }
  return { text: candidate, sentenceBoundary: false };
}

function truncateTailAtSentence(text, limit) {
  if (text.length <= limit) {
    return { text, sentenceBoundary: false };
  }
  const candidate = text.slice(text.length - limit);
  const maxSkip = Math.floor(limit / 2);
  SENTENCE_END_RE.lastIndex = 0;
  let match;
  while ((match = SENTENCE_END_RE.exec(candidate)) !== null) {
    let startNext = match.index + match[0].length;
    while (startNext < candidate.length && /\s/.test(candidate[startNext])) {
      startNext += 1;
    }
    if (startNext > 0 && startNext <= maxSkip && startNext < candidate.length) {
      return { text: candidate.slice(startNext), sentenceBoundary: true };
    }
  }
  return { text: candidate, sentenceBoundary: false };
}

/**
 * Keeps only the leading `limit` characters cleanly, snapping to a sentence boundary where possible.
 * @param {string} text
 * @param {number} [limit]
 */
export function trimJdHead(text, limit = JD_MAX_CHARS) {
  const str = typeof text === "string" ? text : String(text || "");
  const status = analyzeJdLength(str, limit);
  if (!status.isOverLimit) {
    return {
      text: str,
      originalLength: status.length,
      finalLength: status.length,
      ignoredChars: 0,
      wasTruncated: false,
      strategy: "none",
      sentenceBoundary: false,
    };
  }
  const sliced = truncateHeadAtSentence(str, status.limit);
  return {
    text: sliced.text,
    originalLength: status.length,
    finalLength: sliced.text.length,
    ignoredChars: Math.max(0, status.length - sliced.text.length),
    wasTruncated: true,
    strategy: "head",
    sentenceBoundary: sliced.sentenceBoundary,
  };
}

/**
 * Preserves the first and last sections of an over-limit job description within `limit`.
 * @param {string} text
 * @param {number} [limit]
 */
export function trimJdHeadAndTail(text, limit = JD_MAX_CHARS) {
  const str = typeof text === "string" ? text : String(text || "");
  const status = analyzeJdLength(str, limit);
  if (!status.isOverLimit) {
    return {
      text: str,
      originalLength: status.length,
      finalLength: status.length,
      ignoredChars: 0,
      wasTruncated: false,
      strategy: "none",
      sentenceBoundary: false,
    };
  }

  if (status.limit <= HEAD_TAIL_SEPARATOR.length + 10) {
    return trimJdHead(str, status.limit);
  }

  const usable = status.limit - HEAD_TAIL_SEPARATOR.length;
  const headLen = Math.floor(usable / 2);
  const tailLen = usable - headLen;
  const headPart = truncateHeadAtSentence(str, headLen);
  const tailPart = truncateTailAtSentence(str, tailLen);
  let combined = `${headPart.text}${HEAD_TAIL_SEPARATOR}${tailPart.text}`;
  if (combined.length > status.limit) {
    combined = combined.slice(0, status.limit);
  }

  return {
    text: combined,
    originalLength: status.length,
    finalLength: combined.length,
    ignoredChars: Math.max(0, status.length - combined.length),
    wasTruncated: true,
    strategy: "head_tail",
    sentenceBoundary: headPart.sentenceBoundary || tailPart.sentenceBoundary,
  };
}
