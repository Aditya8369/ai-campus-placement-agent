/**
 * Voice Recognition Language Selector & Persistence Helper (#2232)
 * Manages SpeechRecognition input language selection separately from AI feedback language.
 */
(function (global) {
  "use strict";

  const DEFAULT_VOICE_LANG = "en-US";
  const VOICE_LANG_STORAGE_KEY = "interview_voice_recognition_lang_v1";
  const UNSUPPORTED_LANGS_STORAGE_KEY = "interview_voice_unsupported_langs_v1";

  const DEFAULT_LANGUAGE_CATALOG = [
    { code: "en-US", label: "English (US)" },
    { code: "en-IN", label: "English (India)" },
    { code: "en-GB", label: "English (UK)" },
    { code: "hi-IN", label: "Hindi (India)" },
    { code: "ta-IN", label: "Tamil (India)" },
    { code: "te-IN", label: "Telugu (India)" },
    { code: "kn-IN", label: "Kannada (India)" },
    { code: "mr-IN", label: "Marathi (India)" },
    { code: "bn-IN", label: "Bengali (India)" },
    { code: "es-ES", label: "Spanish (Spain)" },
    { code: "fr-FR", label: "French (France)" },
    { code: "de-DE", label: "German (Germany)" }
  ];

  function safeReadStorage(key) {
    try {
      return global.localStorage ? global.localStorage.getItem(key) : null;
    } catch (_) {
      return null;
    }
  }

  function safeWriteStorage(key, value) {
    try {
      if (global.localStorage) {
        global.localStorage.setItem(key, value);
      }
    } catch (_) {}
  }

  function loadUnsupportedSet() {
    const raw = safeReadStorage(UNSUPPORTED_LANGS_STORAGE_KEY);
    if (!raw) return new Set();
    try {
      const parsed = JSON.parse(raw);
      return new Set(Array.isArray(parsed) ? parsed.map((x) => String(x).trim()).filter(Boolean) : []);
    } catch (_) {
      return new Set();
    }
  }

  function saveUnsupportedSet(setObj) {
    try {
      safeWriteStorage(UNSUPPORTED_LANGS_STORAGE_KEY, JSON.stringify(Array.from(setObj)));
    } catch (_) {}
  }

  function normalizeTag(tag) {
    return String(tag || "").trim();
  }

  function collectBrowserLanguagePool() {
    const pool = [];
    const seen = new Set();

    function addTag(code, label) {
      const clean = normalizeTag(code);
      if (!clean || seen.has(clean.toLowerCase())) return;
      seen.add(clean.toLowerCase());
      pool.push({ code: clean, label: label || clean });
    }

    DEFAULT_LANGUAGE_CATALOG.forEach((item) => addTag(item.code, item.label));

    const SpeechRec = global.SpeechRecognition || global.webkitSpeechRecognition;
    if (SpeechRec && Array.isArray(SpeechRec.supportedLanguages)) {
      SpeechRec.supportedLanguages.forEach((code) => addTag(code, code));
    }

    if (typeof global.speechSynthesis !== "undefined" && typeof global.speechSynthesis.getVoices === "function") {
      try {
        const voices = global.speechSynthesis.getVoices() || [];
        voices.forEach((v) => {
          if (v && v.lang) {
            addTag(v.lang, v.lang);
          }
        });
      } catch (_) {}
    }

    if (typeof navigator !== "undefined" && Array.isArray(navigator.languages)) {
      navigator.languages.forEach((tag) => addTag(tag, tag));
    }

    return pool;
  }

  function getExplicitUnsupportedReasons(SpeechRec) {
    const unsupported = loadUnsupportedSet();
    const hasSpeechApi = Boolean(SpeechRec);

    let explicitAllowlist = null;
    if (SpeechRec && Array.isArray(SpeechRec.supportedLanguages) && SpeechRec.supportedLanguages.length > 0) {
      explicitAllowlist = new Set(SpeechRec.supportedLanguages.map((c) => String(c).trim().toLowerCase()));
    }

    return { hasSpeechApi, unsupported, explicitAllowlist };
  }

  function isLanguageSupported(code, state) {
    const clean = normalizeTag(code);
    if (!clean || !state.hasSpeechApi) return false;
    if (state.unsupported.has(clean)) return false;
    if (state.explicitAllowlist && !state.explicitAllowlist.has(clean.toLowerCase())) {
      return false;
    }
    return true;
  }

  function getPreferredLanguage() {
    const saved = normalizeTag(safeReadStorage(VOICE_LANG_STORAGE_KEY));
    const SpeechRec = global.SpeechRecognition || global.webkitSpeechRecognition;
    const state = getExplicitUnsupportedReasons(SpeechRec);
    if (saved && isLanguageSupported(saved, state)) {
      return saved;
    }
    return DEFAULT_VOICE_LANG;
  }

  function setPreferredLanguage(code) {
    const clean = normalizeTag(code) || DEFAULT_VOICE_LANG;
    safeWriteStorage(VOICE_LANG_STORAGE_KEY, clean);
    return clean;
  }

  function markLanguageUnsupported(code) {
    const clean = normalizeTag(code);
    if (!clean) return;
    const setObj = loadUnsupportedSet();
    setObj.add(clean);
    saveUnsupportedSet(setObj);
  }

  function syncSelectElement(selectEl, noticeEl, onLanguageChange) {
    if (!selectEl) return DEFAULT_VOICE_LANG;

    const SpeechRec = global.SpeechRecognition || global.webkitSpeechRecognition;
    const catalog = collectBrowserLanguagePool();
    const state = getExplicitUnsupportedReasons(SpeechRec);

    function renderOptions(preferredCode) {
      selectEl.innerHTML = "";
      let unsupportedCount = 0;

      catalog.forEach((item) => {
        const opt = document.createElement("option");
        opt.value = item.code;
        const supported = isLanguageSupported(item.code, state);
        if (!supported) {
          opt.disabled = true;
          opt.textContent = `${item.label} (Unsupported in this browser)`;
          unsupportedCount += 1;
        } else {
          opt.textContent = item.label;
        }
        selectEl.appendChild(opt);
      });

      const savedRaw = normalizeTag(safeReadStorage(VOICE_LANG_STORAGE_KEY));
      let activeLang = preferredCode || DEFAULT_VOICE_LANG;

      if (!state.hasSpeechApi) {
        selectEl.disabled = true;
        selectEl.value = DEFAULT_VOICE_LANG;
        if (noticeEl) {
          noticeEl.textContent = "Voice recognition is not supported by this browser. All speech languages are disabled.";
          noticeEl.classList.remove("d-none");
        }
        return DEFAULT_VOICE_LANG;
      }

      selectEl.disabled = false;

      if (!isLanguageSupported(activeLang, state)) {
        const fallback = catalog.find((c) => isLanguageSupported(c.code, state));
        const rejectedLabel = activeLang;
        activeLang = fallback ? fallback.code : DEFAULT_VOICE_LANG;
        setPreferredLanguage(activeLang);
        if (noticeEl) {
          noticeEl.textContent = `${rejectedLabel} is not supported by this browser's speech recognition. Switched to ${activeLang}.`;
          noticeEl.classList.remove("d-none");
        }
      } else if (savedRaw && !isLanguageSupported(savedRaw, state) && noticeEl) {
        noticeEl.textContent = `Previously selected language (${savedRaw}) is not supported in this browser; using ${activeLang}.`;
        noticeEl.classList.remove("d-none");
      } else if (unsupportedCount > 0 && noticeEl) {
        noticeEl.textContent = "Some languages are disabled because they are unsupported by your browser's speech recognition.";
        noticeEl.classList.remove("d-none");
      } else if (noticeEl) {
        noticeEl.classList.add("d-none");
        noticeEl.textContent = "";
      }

      selectEl.value = activeLang;
      return activeLang;
    }

    let currentLang = renderOptions(getPreferredLanguage());

    // Support newer Web Speech `SpeechRecognition.available()` capability API when provided
    if (SpeechRec && typeof SpeechRec.available === "function") {
      Promise.all(
        catalog.map(async (item) => {
          try {
            const avail = await SpeechRec.available({ langs: [item.code] });
            return { code: item.code, available: avail !== "unavailable" };
          } catch (_) {
            return { code: item.code, available: true };
          }
        })
      ).then((results) => {
        let changed = false;
        results.forEach((r) => {
          if (!r.available) {
            state.unsupported.add(r.code);
            markLanguageUnsupported(r.code);
            changed = true;
          }
        });
        if (changed) {
          currentLang = renderOptions(currentLang);
          if (typeof onLanguageChange === "function") {
            onLanguageChange(currentLang, { isInitialSync: true });
          }
        }
      }).catch(() => {});
    }

    if (selectEl.dataset.voiceLangBound !== "true") {
      selectEl.dataset.voiceLangBound = "true";
      selectEl.addEventListener("change", () => {
        const chosen = normalizeTag(selectEl.value);
        const latestState = getExplicitUnsupportedReasons(global.SpeechRecognition || global.webkitSpeechRecognition);
        if (!isLanguageSupported(chosen, latestState)) {
          if (noticeEl) {
            noticeEl.textContent = `${chosen} is unsupported in this browser and cannot be used for recognition.`;
            noticeEl.classList.remove("d-none");
          }
          selectEl.value = currentLang;
          return;
        }
        currentLang = setPreferredLanguage(chosen);
        if (noticeEl) {
          noticeEl.classList.add("d-none");
          noticeEl.textContent = "";
        }
        if (typeof onLanguageChange === "function") {
          onLanguageChange(currentLang, { isInitialSync: false });
        }
      });
    }

    return currentLang;
  }

  function handleLanguageNotSupportedError(failedLang, selectEl, noticeEl) {
    const failed = normalizeTag(failedLang) || getPreferredLanguage();
    markLanguageUnsupported(failed);
    const fallback = DEFAULT_VOICE_LANG;
    if (failed.toLowerCase() !== fallback.toLowerCase()) {
      setPreferredLanguage(fallback);
    }
    const nextLang = syncSelectElement(selectEl, noticeEl);
    if (noticeEl) {
      noticeEl.textContent = `Speech recognition language "${failed}" is not supported by your browser. Disabled "${failed}" and switched to ${nextLang}.`;
      noticeEl.classList.remove("d-none");
    }
    return nextLang;
  }

  global.VoiceRecognitionLanguage = {
    DEFAULT_VOICE_LANG,
    VOICE_LANG_STORAGE_KEY,
    DEFAULT_LANGUAGE_CATALOG,
    getPreferredLanguage,
    setPreferredLanguage,
    markLanguageUnsupported,
    syncSelectElement,
    handleLanguageNotSupportedError,
    collectBrowserLanguagePool
  };
})(window);
