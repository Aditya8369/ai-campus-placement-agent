/**
 * Dialog Keyboard Focus Return (static/js/modules/dialog_focus_return.js)
 * Tracks the opener control for each dialog/modal and restores keyboard focus
 * when the dialog closes via button click or Escape key (#1598).
 */

function createDialogFocusController() {
  const openerStack = [];

  return {
    onDialogOpen(dialogId, openerEl) {
      const target = openerEl || (typeof document !== 'undefined' ? document.activeElement : null);
      if (target) {
        openerStack.push({ dialogId, target });
      }
    },
    onDialogClose(dialogId) {
      for (let i = openerStack.length - 1; i >= 0; i -= 1) {
        if (openerStack[i].dialogId === dialogId) {
          const entry = openerStack.splice(i, 1)[0];
          if (entry.target && typeof entry.target.focus === 'function') {
            entry.target.focus();
            return true;
          }
        }
      }
      return false;
    },
    pendingCount() {
      return openerStack.length;
    },
  };
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { createDialogFocusController };
}
