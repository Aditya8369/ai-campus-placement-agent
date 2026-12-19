/**
 * Pure Phone Screening Timer, Progress, Word-Count & Checklist Helpers (#2229, #2321)
 * Zero DOM dependencies — tested with Vitest.
 */

export const MAX_SCREENING_SECONDS = 300;

/**
 * Formats a second count as zero-padded MM:SS (clamped at 00:00).
 * @param {number} totalSec
 * @returns {string}
 */
export function formatMmSs(totalSec) {
  const num = Number(totalSec);
  if (!Number.isFinite(num) || num <= 0) {
    return "00:00";
  }
  const clamped = Math.floor(num);
  const m = String(Math.floor(clamped / 60)).padStart(2, "0");
  const s = String(clamped % 60).padStart(2, "0");
  return `${m}:${s}`;
}

/**
 * Counts whitespace-separated words in an answer string.
 * @param {string} text
 * @returns {number}
 */
export function countWords(text) {
  if (typeof text !== "string") return 0;
  const trimmed = text.trim();
  return trimmed ? trimmed.split(/\s+/).filter(Boolean).length : 0;
}

/**
 * Formats a word count into singular/plural label text.
 * @param {number} count
 * @returns {string}
 */
export function formatWordCountLabel(count) {
  const safe = Math.max(0, Math.floor(Number(count) || 0));
  return `${safe} word${safe === 1 ? "" : "s"}`;
}

/**
 * Advances elapsed time by `tickSeconds` and returns updated countdown state.
 * @param {number} elapsedSeconds
 * @param {number} [maxSeconds=MAX_SCREENING_SECONDS]
 * @param {number} [tickSeconds=1]
 */
export function stepCountdown(
  elapsedSeconds,
  maxSeconds = MAX_SCREENING_SECONDS,
  tickSeconds = 1
) {
  const safeMax = Math.max(0, Number(maxSeconds) || 0);
  const nextElapsed = Math.max(0, (Number(elapsedSeconds) || 0) + Math.max(0, Number(tickSeconds) || 0));
  const secondsLeft = Math.max(0, safeMax - nextElapsed);
  return {
    elapsedSeconds: nextElapsed,
    secondsLeft,
    formattedTime: formatMmSs(secondsLeft),
    expired: secondsLeft === 0,
  };
}

/**
 * Computes rounded completion percentage for 1-based step progress.
 * @param {number} currentIndex Zero-based question index
 * @param {number} totalQuestions
 * @returns {number}
 */
export function computeQuestionProgressPct(currentIndex, totalQuestions) {
  const total = Math.floor(Number(totalQuestions) || 0);
  if (total <= 0) return 0;
  const boundedIdx = Math.max(0, Math.min(total - 1, Math.floor(Number(currentIndex) || 0)));
  return Math.round(((boundedIdx + 1) / total) * 100);
}

/**
 * Evaluates quiet-call checklist readiness from selected and total item counts.
 * @param {string[]} checkedIds
 * @param {number} totalItems
 */
export function evaluateChecklistReadiness(checkedIds, totalItems) {
  const total = Math.max(0, Math.floor(Number(totalItems) || 0));
  const uniqueChecked = Array.isArray(checkedIds) ? new Set(checkedIds.filter(Boolean)).size : 0;
  const ready = total > 0 && uniqueChecked >= total;
  return {
    checkedCount: uniqueChecked,
    totalCount: total,
    isReady: ready,
  };
}
