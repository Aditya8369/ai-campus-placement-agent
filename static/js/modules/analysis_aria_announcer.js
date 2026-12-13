/**
 * Screen-Reader Analysis Progress Announcer (static/js/modules/analysis_aria_announcer.js)
 * Updates an ARIA live region on meaningful analysis milestones (started, step changed,
 * completed, failed) without spamming screen readers on every percentage tick (#1599).
 */

function createAnalysisAnnouncer(liveRegionEl) {
  let lastAnnouncedKey = '';

  return {
    announceMilestone(status, stepName) {
      const key = `${status}:${stepName || ''}`;
      if (key === lastAnnouncedKey) return false;
      lastAnnouncedKey = key;

      let message = '';
      let politeness = 'polite';

      if (status === 'started') {
        message = 'Resume analysis started.';
      } else if (status === 'step_complete' && stepName) {
        message = `Completed step: ${stepName}.`;
      } else if (status === 'completed') {
        message = 'Resume analysis complete. Your results are ready.';
      } else if (status === 'failed') {
        message = 'Resume analysis failed. Please review the error message.';
        politeness = 'assertive';
      } else {
        return false;
      }

      if (liveRegionEl) {
        liveRegionEl.setAttribute('aria-live', politeness);
        liveRegionEl.textContent = message;
      }
      return { announced: true, politeness, message };
    },
  };
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { createAnalysisAnnouncer };
}
