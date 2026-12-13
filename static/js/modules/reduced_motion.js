/**
 * Reduced-Motion Preference Helper (static/js/modules/reduced_motion.js)
 * Detects `prefers-reduced-motion: reduce` so JS-driven scrolling and
 * chart/UI animations respect user accessibility preferences (#1602).
 */

function prefersReducedMotion(win) {
  const target = win || (typeof window !== 'undefined' ? window : null);
  if (!target || typeof target.matchMedia !== 'function') return false;
  return Boolean(target.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

function getSafeScrollBehavior(win) {
  return prefersReducedMotion(win) ? 'auto' : 'smooth';
}

function getSafeAnimationDurationMs(defaultMs, win) {
  return prefersReducedMotion(win) ? 0 : defaultMs;
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    prefersReducedMotion,
    getSafeScrollBehavior,
    getSafeAnimationDurationMs,
  };
}
