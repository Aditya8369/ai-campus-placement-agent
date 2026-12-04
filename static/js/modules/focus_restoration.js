/**
 * Focus Restoration Manager (static/js/modules/focus_restoration.js)
 * ==================================================================
 * Implements accessible keyboard focus restoration when dialogs, modals,
 * feedback popups, and side panels are opened and closed across desktop and mobile. (Issue #830)
 */

class FocusRestorationManager {
    constructor() {
        this.previousFocusedElements = new Map();
    }

    /**
     * Stores the currently focused element before opening a dialog.
     * @param {string} dialogId - Unique identifier for the modal/dialog
     */
    captureFocusBeforeOpen(dialogId) {
        if (typeof document !== 'undefined' && document.activeElement) {
            this.previousFocusedElements.set(dialogId, document.activeElement);
        }
    }

    /**
     * Restores keyboard focus back to the triggering trigger element when dialog closes.
     * @param {string} dialogId - Unique identifier for the modal/dialog
     * @returns {boolean} - True if focus was successfully restored
     */
    restoreFocusOnClose(dialogId) {
        const triggerEl = this.previousFocusedElements.get(dialogId);
        if (triggerEl && typeof triggerEl.focus === 'function') {
            try {
                triggerEl.focus();
                this.previousFocusedElements.delete(dialogId);
                return true;
            } catch (e) {
                console.warn('Failed to restore focus to element:', e);
            }
        }
        return false;
    }

    /**
     * Clears tracked focus elements.
     */
    clear() {
        this.previousFocusedElements.clear();
    }
}

if (typeof module !== 'undefined' && module.exports) {
    module.exports = { FocusRestorationManager };
}
