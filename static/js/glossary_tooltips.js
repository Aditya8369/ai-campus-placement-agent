/**
 * Data-Driven Accessible Glossary Tooltips
 * Reads terms from window.__GLOSSARY_TOOLTIP_TERMS__ (or /api/glossary/terms)
 * so new terms can be added through data/placement_glossary.json only.
 * Supports mouse hover, keyboard Tab/Enter/Space/Escape, and screen readers.
 */
(function () {
  if (typeof window !== "undefined" && window.__LITE_MODE__) {
    return;
  }
  const SKIP_TAGS = new Set([
    "SCRIPT", "STYLE", "NOSCRIPT", "TEXTAREA", "INPUT", "SELECT", "OPTION",
    "CODE", "PRE", "A", "BUTTON", "ABBR", "SVG", "CANVAS", "H1",
  ]);

  function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function createTooltipPopup() {
    let popup = document.getElementById("glossaryTooltipPopup");
    if (popup) return popup;
    popup = document.createElement("div");
    popup.id = "glossaryTooltipPopup";
    popup.className = "glossary-tooltip-popup d-none";
    popup.setAttribute("role", "tooltip");
    popup.setAttribute("aria-hidden", "true");
    document.body.appendChild(popup);
    return popup;
  }

  function showPopup(target, popup) {
    const acronym = target.getAttribute("data-term-acronym") || target.textContent;
    const fullName = target.getAttribute("data-term-full") || "";
    const defText = target.getAttribute("data-term-def") || "";
    if (!defText) return;

    popup.innerHTML = "";
    const titleEl = document.createElement("div");
    titleEl.className = "fw-bold mb-1";
    titleEl.textContent = fullName ? `${acronym} — ${fullName}` : acronym;

    const bodyEl = document.createElement("div");
    bodyEl.textContent = defText;

    popup.append(titleEl, bodyEl);
    popup.classList.remove("d-none");
    popup.setAttribute("aria-hidden", "false");
    target.setAttribute("aria-expanded", "true");

    const rect = target.getBoundingClientRect();
    const scrollX = window.scrollX || window.pageXOffset;
    const scrollY = window.scrollY || window.pageYOffset;
    const top = Math.max(8 + scrollY, rect.top + scrollY - popup.offsetHeight - 8);
    const left = Math.min(
      Math.max(8 + scrollX, rect.left + scrollX),
      window.innerWidth + scrollX - popup.offsetWidth - 12
    );
    popup.style.top = `${top}px`;
    popup.style.left = `${left}px`;
  }

  function hidePopup(popup) {
    popup.classList.add("d-none");
    popup.setAttribute("aria-hidden", "true");
    document.querySelectorAll('.glossary-term-tip[aria-expanded="true"]').forEach((el) => {
      el.setAttribute("aria-expanded", "false");
    });
  }

  function annotateContainer(rootEl, terms) {
    if (!rootEl || !terms.length) return;
    const termMap = new Map();
    const patterns = [];
    terms.forEach((t) => {
      const key = t.acronym.toLowerCase();
      if (!termMap.has(key)) {
        termMap.set(key, t);
        patterns.push(`(?<![A-Za-z0-9_])${escapeRegex(t.acronym)}(?![A-Za-z0-9_])`);
      }
    });
    if (!patterns.length) return;

    const regex = new RegExp(patterns.join("|"), "g");
    const walker = document.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        let parent = node.parentElement;
        while (parent) {
          if (SKIP_TAGS.has(parent.tagName) || parent.classList.contains("glossary-term-tip")) {
            return NodeFilter.FILTER_REJECT;
          }
          parent = parent.parentElement;
        }
        return NodeFilter.FILTER_ACCEPT;
      },
    });

    const textNodes = [];
    let current;
    while ((current = walker.nextNode())) {
      textNodes.push(current);
    }

    textNodes.forEach((node) => {
      const text = node.nodeValue;
      regex.lastIndex = 0;
      if (!regex.test(text)) return;
      regex.lastIndex = 0;

      const frag = document.createDocumentFragment();
      let lastIdx = 0;
      let match;
      while ((match = regex.exec(text)) !== null) {
        const matchedText = match[0];
        const info = termMap.get(matchedText.toLowerCase());
        if (!info) continue;
        if (match.index > lastIdx) {
          frag.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
        }
        const abbr = document.createElement("abbr");
        abbr.className = "glossary-term-tip";
        abbr.setAttribute("tabindex", "0");
        abbr.setAttribute("role", "button");
        abbr.setAttribute("aria-expanded", "false");
        abbr.setAttribute("aria-describedby", "glossaryTooltipPopup");
        abbr.setAttribute("data-term-acronym", info.acronym);
        abbr.setAttribute("data-term-full", info.full_name || "");
        abbr.setAttribute("data-term-def", info.definition);
        abbr.setAttribute(
          "aria-label",
          info.full_name ? `${info.acronym} (${info.full_name}): ${info.definition}` : `${info.acronym}: ${info.definition}`
        );
        abbr.textContent = matchedText;
        frag.appendChild(abbr);
        lastIdx = match.index + matchedText.length;
      }
      if (lastIdx < text.length) {
        frag.appendChild(document.createTextNode(text.slice(lastIdx)));
      }
      if (node.parentNode) {
        node.parentNode.replaceChild(frag, node);
      }
    });
  }

  async function initGlossaryTooltips() {
    let terms = Array.isArray(window.__GLOSSARY_TOOLTIP_TERMS__) ? window.__GLOSSARY_TOOLTIP_TERMS__ : [];
    if (!terms.length) {
      try {
        const resp = await fetch("/api/glossary/terms");
        if (resp.ok) {
          const data = await resp.json();
          terms = data.terms || [];
        }
      } catch {
        terms = [];
      }
    }
    if (!terms.length) return;

    const rootEl = document.querySelector("main") || document.body;
    annotateContainer(rootEl, terms);

    const popup = createTooltipPopup();
    let activeTarget = null;

    document.addEventListener("mouseover", (e) => {
      const tip = e.target.closest(".glossary-term-tip");
      if (!tip) return;
      activeTarget = tip;
      showPopup(tip, popup);
    });

    document.addEventListener("mouseout", (e) => {
      const tip = e.target.closest(".glossary-term-tip");
      if (!tip) return;
      if (activeTarget === tip) activeTarget = null;
      hidePopup(popup);
    });

    document.addEventListener("focusin", (e) => {
      const tip = e.target.closest(".glossary-term-tip");
      if (!tip) return;
      activeTarget = tip;
      showPopup(tip, popup);
    });

    document.addEventListener("focusout", (e) => {
      const tip = e.target.closest(".glossary-term-tip");
      if (!tip) return;
      hidePopup(popup);
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        hidePopup(popup);
        return;
      }
      const tip = e.target.closest(".glossary-term-tip");
      if (!tip) return;
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        const expanded = tip.getAttribute("aria-expanded") === "true";
        if (expanded) hidePopup(popup);
        else showPopup(tip, popup);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initGlossaryTooltips);
  } else {
    initGlossaryTooltips();
  }
})();
