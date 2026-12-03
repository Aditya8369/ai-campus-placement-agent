/**
 * Accessible Controlled Vocabulary Autocomplete (#1149)
 * ====================================================
 * Provides ARIA 1.2 combobox + listbox keyboard navigation (ArrowDown, ArrowUp,
 * Enter, Escape) for College and Branch inputs, suggesting canonical terms when
 * typing common aliases (e.g. 'CSE', 'C.S.E.', 'Computer Science', 'IITB') and
 * allowing an 'Other' entry routed to maintainer moderation.
 */
(function () {
  "use strict";

  function normKey(text) {
    return String(text || "")
      .trim()
      .toLowerCase()
      .replace(/&/g, " and ")
      .replace(/(?<=\w)\.(?=\w)/g, "")
      .replace(/[^\w\s]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function compactKey(text) {
    return normKey(text).replace(/\s+/g, "");
  }

  function matchItems(vocab, query, limit) {
    const qNorm = normKey(query);
    const qCompact = compactKey(query);
    const scored = [];

    for (const entry of vocab || []) {
      const canonical = String(entry.canonical || "").trim();
      if (!canonical) continue;
      const aliases = Array.isArray(entry.aliases) ? entry.aliases.map(String) : [];
      const code = entry.code ? String(entry.code) : "";
      const cNorm = normKey(canonical);
      const cCompact = compactKey(canonical);

      if (!qNorm) {
        scored.push({ rank: 3, canonical, matchedAlias: null });
        continue;
      }

      if (cNorm === qNorm || (code && compactKey(code) === qCompact)) {
        scored.push({
          rank: 0,
          canonical,
          matchedAlias: code && compactKey(code) === qCompact ? code : null,
        });
        continue;
      }

      let rank = null;
      let matchedAlias = null;
      if (cNorm.startsWith(qNorm)) {
        rank = 1;
      } else if (cNorm.includes(qNorm) || (qCompact && cCompact.includes(qCompact))) {
        rank = 2;
      }

      for (const alias of aliases) {
        const aNorm = normKey(alias);
        const aCompact = compactKey(alias);
        if (aNorm === qNorm || (qCompact && aCompact === qCompact)) {
          rank = 0;
          matchedAlias = alias;
          break;
        }
        if (aNorm.startsWith(qNorm) || (qCompact && aCompact.startsWith(qCompact))) {
          if (rank === null || rank > 1) {
            rank = 1;
            matchedAlias = alias;
          }
        } else if (aNorm.includes(qNorm) || (qCompact && aCompact.includes(qCompact))) {
          if (rank === null || rank > 2) {
            rank = 2;
            matchedAlias = alias;
          }
        }
      }

      if (rank !== null) {
        scored.push({ rank, canonical, matchedAlias });
      }
    }

    scored.sort((a, b) => a.rank - b.rank || a.canonical.localeCompare(b.canonical));
    return scored.slice(0, limit || 8);
  }

  function bindCombobox(options) {
    const input = document.getElementById(options.inputId);
    const listbox = document.getElementById(options.listboxId);
    const otherGroup = options.otherGroupId ? document.getElementById(options.otherGroupId) : null;
    const otherInput = options.otherInputId ? document.getElementById(options.otherInputId) : null;
    const hintEl = options.hintId ? document.getElementById(options.hintId) : null;

    if (!input || !listbox || input.dataset.vocabBound === "1") return;
    input.dataset.vocabBound = "1";

    const vocab = options.vocab || [];
    let activeIndex = -1;
    let currentOptions = [];

    function setExpanded(expanded) {
      input.setAttribute("aria-expanded", expanded ? "true" : "false");
      if (expanded) {
        listbox.classList.remove("d-none");
      } else {
        listbox.classList.add("d-none");
        activeIndex = -1;
        input.setAttribute("aria-activedescendant", "");
      }
    }

    function toggleOtherField(showOther) {
      if (!otherGroup) return;
      if (showOther) {
        otherGroup.classList.remove("d-none");
        if (otherInput && !otherInput.value.trim() && input.value.trim() && normKey(input.value) !== "other") {
          otherInput.value = input.value.trim();
        }
      } else {
        otherGroup.classList.add("d-none");
      }
    }

    function selectItem(item) {
      if (item.isOther) {
        input.value = "Other";
        toggleOtherField(true);
        if (hintEl) {
          hintEl.textContent = "Custom entry will be queued for maintainer moderation.";
        }
        if (otherInput) otherInput.focus();
      } else {
        input.value = item.canonical;
        toggleOtherField(false);
        if (otherInput) otherInput.value = "";
        if (hintEl) {
          hintEl.textContent = item.matchedAlias
            ? `Canonical: ${item.canonical} (matched "${item.matchedAlias}")`
            : `Canonical: ${item.canonical}`;
        }
      }
      setExpanded(false);
    }

    function renderSuggestions() {
      const q = input.value;
      const matches = matchItems(vocab, q, 8);
      currentOptions = matches.concat([{ canonical: "Other", isOther: true }]);
      listbox.innerHTML = "";
      activeIndex = -1;

      currentOptions.forEach((item, idx) => {
        const li = document.createElement("li");
        li.id = `${options.listboxId}-opt-${idx}`;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", "false");
        li.className = "list-group-item list-group-item-action py-2 px-3 small d-flex justify-content-between align-items-center";
        li.style.cursor = "pointer";

        const labelSpan = document.createElement("span");
        labelSpan.className = item.isOther ? "fw-semibold text-primary" : "fw-medium text-dark";
        labelSpan.textContent = item.isOther ? "Other (enter custom value for review)" : item.canonical;
        li.appendChild(labelSpan);

        if (item.matchedAlias) {
          const aliasBadge = document.createElement("span");
          aliasBadge.className = "badge bg-light text-secondary border ms-2";
          aliasBadge.textContent = `Alias: ${item.matchedAlias}`;
          li.appendChild(aliasBadge);
        }

        li.addEventListener("mousedown", (evt) => {
          evt.preventDefault();
          selectItem(item);
        });
        listbox.appendChild(li);
      });

      setExpanded(true);
    }

    function updateActiveHighlight() {
      const items = listbox.querySelectorAll('[role="option"]');
      items.forEach((el, idx) => {
        const isActive = idx === activeIndex;
        el.classList.toggle("active", isActive);
        el.setAttribute("aria-selected", isActive ? "true" : "false");
        if (isActive) {
          input.setAttribute("aria-activedescendant", el.id);
          el.scrollIntoView({ block: "nearest" });
        }
      });
    }

    input.addEventListener("focus", renderSuggestions);
    input.addEventListener("input", () => {
      if (normKey(input.value) === "other") {
        toggleOtherField(true);
      } else {
        toggleOtherField(false);
      }
      renderSuggestions();
    });

    input.addEventListener("keydown", (evt) => {
      if (listbox.classList.contains("d-none")) {
        if (evt.key === "ArrowDown") {
          evt.preventDefault();
          renderSuggestions();
        }
        return;
      }

      if (evt.key === "ArrowDown") {
        evt.preventDefault();
        activeIndex = (activeIndex + 1) % currentOptions.length;
        updateActiveHighlight();
      } else if (evt.key === "ArrowUp") {
        evt.preventDefault();
        activeIndex = activeIndex <= 0 ? currentOptions.length - 1 : activeIndex - 1;
        updateActiveHighlight();
      } else if (evt.key === "Enter" && activeIndex >= 0 && currentOptions[activeIndex]) {
        evt.preventDefault();
        selectItem(currentOptions[activeIndex]);
      } else if (evt.key === "Escape") {
        evt.preventDefault();
        setExpanded(false);
      }
    });

    document.addEventListener("click", (evt) => {
      if (!listbox.contains(evt.target) && evt.target !== input) {
        setExpanded(false);
      }
    });
  }

  window.VocabularyAutocomplete = {
    bindCombobox,
    matchItems,
  };
})();
