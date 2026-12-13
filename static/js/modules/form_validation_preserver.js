/**
 * Form Input Preserver on Validation Failure (static/js/modules/form_validation_preserver.js)
 * Prevents form reset/clearing when client-side validation fails, snapshots
 * field values, and focuses the first invalid control (#1603).
 */

function captureFormSnapshot(formEl) {
  if (!formEl || !formEl.elements) return {};
  const snapshot = {};
  Array.from(formEl.elements).forEach((el) => {
    if (!el.name || el.type === 'password' || el.type === 'file') return;
    if (el.type === 'checkbox' || el.type === 'radio') {
      snapshot[el.name] = Boolean(el.checked);
    } else {
      snapshot[el.name] = el.value;
    }
  });
  return snapshot;
}

function restoreFormSnapshot(formEl, snapshot) {
  if (!formEl || !formEl.elements || !snapshot) return;
  Array.from(formEl.elements).forEach((el) => {
    if (!el.name || !(el.name in snapshot)) return;
    if (el.type === 'checkbox' || el.type === 'radio') {
      el.checked = Boolean(snapshot[el.name]);
    } else if (el.type !== 'file') {
      el.value = snapshot[el.name];
    }
  });
}

function handleValidationFailure(event, formEl, errors) {
  if (event && typeof event.preventDefault === 'function') {
    event.preventDefault();
  }
  const snapshot = captureFormSnapshot(formEl);
  if (errors && errors.length > 0 && errors[0].element && typeof errors[0].element.focus === 'function') {
    errors[0].element.focus();
  }
  return { preserved: true, snapshot };
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { captureFormSnapshot, restoreFormSnapshot, handleValidationFailure };
}
