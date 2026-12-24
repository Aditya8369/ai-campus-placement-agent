(function () {
  const DEFAULT_APP_URL = "http://127.0.0.1:5000";
  const urlInput = document.getElementById("appUrlInput");
  const sendBtn = document.getElementById("btnClipAndSend");
  const statusEl = document.getElementById("statusMsg");
  const charCountEl = document.getElementById("charCountPreview");

  chrome.storage.local.get(["appUrl"], function (items) {
    if (items && items.appUrl) {
      urlInput.value = items.appUrl;
    }
  });

  sendBtn.addEventListener("click", function () {
    statusEl.textContent = "";
    const rawUrl = (urlInput.value || DEFAULT_APP_URL).trim().replace(/\/+$/, "");
    let parsed;
    try {
      parsed = new URL(rawUrl);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
        throw new Error("Invalid protocol");
      }
    } catch (err) {
      statusEl.textContent = "Please enter a valid http(s) app URL.";
      return;
    }

    chrome.storage.local.set({ appUrl: parsed.origin });

    chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
      const tab = tabs && tabs[0];
      if (!tab || !tab.id) {
        statusEl.textContent = "No active tab found.";
        return;
      }

      chrome.scripting.executeScript(
        { target: { tabId: tab.id }, files: ["extractor.js"] },
        function () {
          chrome.scripting.executeScript(
            {
              target: { tabId: tab.id },
              func: function () {
                return typeof window.extractJobDescriptionFromPage === "function"
                  ? window.extractJobDescriptionFromPage(document, window)
                  : "";
              }
            },
            function (results) {
              const text = results && results[0] ? String(results[0].result || "").trim() : "";
              if (!text) {
                statusEl.textContent = "Could not find job description text on this page. Try selecting the text first.";
                return;
              }
              if (charCountEl) {
                charCountEl.textContent = "Ready to send " + text.length + " character" + (text.length === 1 ? "" : "s") + ".";
              }
              const targetUrl = parsed.origin + "/?job_description=" + encodeURIComponent(text);
              chrome.tabs.create({ url: targetUrl });
            }
          );
        }
      );
    });
  });
})();
