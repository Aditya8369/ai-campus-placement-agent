/**
 * Interview Answer Draft Recovery (static/js/modules/interview_draft_recovery.js)
 * Auto-saves mock interview answer drafts to localStorage and restores them
 * after accidental page refresh (#1605).
 */

function buildDraftStorageKey(sessionId, questionId) {
  return `interview_draft_${sessionId}_${questionId}`;
}

function saveInterviewDraftLocal(sessionId, questionId, text, storage) {
  const store = storage || (typeof localStorage !== 'undefined' ? localStorage : null);
  if (!store) return false;
  const payload = JSON.stringify({ text: text || '', savedAt: new Date().toISOString() });
  store.setItem(buildDraftStorageKey(sessionId, questionId), payload);
  return true;
}

function restoreInterviewDraftLocal(sessionId, questionId, storage) {
  const store = storage || (typeof localStorage !== 'undefined' ? localStorage : null);
  if (!store) return null;
  const raw = store.getItem(buildDraftStorageKey(sessionId, questionId));
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch (e) {
    return null;
  }
}

function clearInterviewDraftLocal(sessionId, questionId, storage) {
  const store = storage || (typeof localStorage !== 'undefined' ? localStorage : null);
  if (!store) return false;
  store.removeItem(buildDraftStorageKey(sessionId, questionId));
  return true;
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    buildDraftStorageKey,
    saveInterviewDraftLocal,
    restoreInterviewDraftLocal,
    clearInterviewDraftLocal,
  };
}
