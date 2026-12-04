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

/**
 * Keeps only the leading `limit` characters cleanly without cutting if <= limit.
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
    };
  }
  const sliced = str.slice(0, status.limit);
  return {
    text: sliced,
    originalLength: status.length,
    finalLength: sliced.length,
    ignoredChars: status.ignoredChars,
    wasTruncated: true,
    strategy: "head",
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
    };
  }

  if (status.limit <= HEAD_TAIL_SEPARATOR.length + 10) {
    return trimJdHead(str, status.limit);
  }

  const usable = status.limit - HEAD_TAIL_SEPARATOR.length;
  const headLen = Math.floor(usable / 2);
  const tailLen = usable - headLen;
  let combined = `${str.slice(0, headLen)}${HEAD_TAIL_SEPARATOR}${str.slice(str.length - tailLen)}`;
  if (combined.length > status.limit) {
    combined = combined.slice(0, status.limit);
  }

  return {
    text: combined,
    originalLength: status.length,
    finalLength: combined.length,
    ignoredChars: status.ignoredChars,
    wasTruncated: true,
    strategy: "head_tail",
  };
}
