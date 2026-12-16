/* Tells the user when a newer service worker has replaced the one that loaded this page (#931). */
(function () {
  if (typeof window !== "undefined" && window.__LITE_MODE__) {
    return;
  }
  if (!('serviceWorker' in navigator)) {
    return;
  }

  function showUpdateNotice() {
    if (document.getElementById('swUpdateNotice')) {
      return;
    }
    var notice = document.createElement('div');
    notice.id = 'swUpdateNotice';
    notice.setAttribute('role', 'status');
    notice.style.cssText = 'position:fixed;left:16px;right:16px;bottom:16px;z-index:2000;' +
      'max-width:420px;margin:0 auto;padding:12px 16px;border-radius:8px;background:#1f2937;' +
      'color:#fff;display:flex;align-items:center;justify-content:space-between;gap:12px;';

    var text = document.createElement('span');
    text.textContent = 'A new version of the app is available.';

    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'btn btn-sm btn-light';
    button.textContent = 'Refresh';
    button.addEventListener('click', function () {
      window.location.reload();
    });

    notice.appendChild(text);
    notice.appendChild(button);
    document.body.appendChild(notice);
  }

  // A first-time install also gains a controller, so only announce replacements.
  var hadController = Boolean(navigator.serviceWorker.controller);
  navigator.serviceWorker.addEventListener('controllerchange', function () {
    if (hadController) {
      showUpdateNotice();
    }
    hadController = true;
  });
})();
