import assert from "node:assert/strict";
import test from "node:test";

import {
  announceCopyStatus,
  copyToClipboard,
  copyWithFeedback,
  extractPlainText,
  writeToClipboard,
} from "../../static/js/modules/utils.js";

function createFakeElement(tagName, { text = "", className = "", attrs = {}, children = [] } = {}) {
  const attributes = new Map(Object.entries(attrs));
  const classes = new Set(className.split(/\s+/).filter(Boolean));
  const childNodes = [...children];
  const el = {
    tagName: tagName.toUpperCase(),
    textContent: text,
    style: {},
    dataset: {},
    parentNode: null,
    classList: {
      add: (...c) => c.forEach((x) => classes.add(x)),
      remove: (...c) => c.forEach((x) => classes.delete(x)),
      contains: (c) => classes.has(c),
    },
    setAttribute(k, v) {
      attributes.set(k, String(v));
    },
    getAttribute(k) {
      return attributes.has(k) ? attributes.get(k) : null;
    },
    removeAttribute(k) {
      attributes.delete(k);
    },
    appendChild(child) {
      child.parentNode = el;
      childNodes.push(child);
      return child;
    },
    removeChild(child) {
      const idx = childNodes.indexOf(child);
      if (idx >= 0) childNodes.splice(idx, 1);
      child.parentNode = null;
    },
    remove() {
      if (el.parentNode) el.parentNode.removeChild(el);
    },
    querySelectorAll(selector) {
      const selectors = selector.split(",").map((s) => s.trim());
      const matched = [];
      const visit = (node) => {
        for (const ch of node._children || []) {
          const isMatch = selectors.some((sel) => {
            if (sel.startsWith(".")) return ch.classList.contains(sel.slice(1));
            if (sel === "[data-copy-ignore]") return ch.getAttribute("data-copy-ignore") !== null;
            if (sel.includes("[aria-hidden='true']")) {
              return ch.tagName === "I" && ch.getAttribute("aria-hidden") === "true";
            }
            return ch.tagName.toLowerCase() === sel.toLowerCase();
          });
          if (isMatch) matched.push(ch);
          visit(ch);
        }
      };
      visit(el);
      return matched;
    },
    cloneNode() {
      const clonedChildren = childNodes.map((c) => c.cloneNode(true));
      const cloned = createFakeElement(tagName, {
        text,
        className: [...classes].join(" "),
        attrs: Object.fromEntries(attributes),
        children: clonedChildren,
      });
      cloned._children.forEach((c) => {
        c.parentNode = cloned;
      });
      return cloned;
    },
    _children: childNodes,
    get innerText() {
      if (el._children.length === 0) return el.textContent;
      return el._children.map((c) => c.innerText).join(" ");
    },
    set innerText(val) {
      el.textContent = val;
    },
  };
  el.innerHTML = text;
  childNodes.forEach((c) => {
    c.parentNode = el;
  });
  return el;
}

function createFakeDocument(execResult = true) {
  const byId = new Map();
  const body = createFakeElement("body");
  return {
    body,
    execCalls: [],
    getElementById(id) {
      return byId.get(id) || null;
    },
    createElement(tag) {
      const created = createFakeElement(tag);
      const origSetAttr = created.setAttribute.bind(created);
      created.setAttribute = (k, v) => {
        origSetAttr(k, v);
        if (k === "id") byId.set(String(v), created);
      };
      let _id = "";
      Object.defineProperty(created, "id", {
        get: () => _id,
        set: (v) => {
          _id = String(v);
          byId.set(_id, created);
        },
      });
      created.focus = () => {};
      created.select = () => {};
      created.setSelectionRange = () => {};
      return created;
    },
    execCommand(cmd) {
      this.execCalls.push(cmd);
      return execResult;
    },
  };
}

test("extractPlainText strips badges and buttons cleanly from DOM nodes", () => {
  const card = createFakeElement("li", {
    children: [
      createFakeElement("span", { text: "High Priority", className: "badge bg-warning" }),
      createFakeElement("span", { text: "Reduced API latency by 40% via caching." }),
      createFakeElement("button", { text: "Copy", className: "btn-copy-suggestion" }),
    ],
  });

  const plain = extractPlainText(card);
  assert.equal(plain, "Reduced API latency by 40% via caching.");
});

test("writeToClipboard uses mocked Clipboard API in secure context", async () => {
  let written = null;
  const mockNav = {
    clipboard: {
      writeText: async (txt) => {
        written = txt;
      },
    },
  };
  const res = await writeToClipboard("  Quantified resume bullet  ", {
    navigator: mockNav,
    window: { isSecureContext: true },
    document: createFakeDocument(false),
  });
  assert.equal(res.ok, true);
  assert.equal(res.method, "clipboard");
  assert.equal(res.permissionDenied, false);
  assert.equal(written, "Quantified resume bullet");
});

test("writeToClipboard falls back to execCommand when Clipboard API rejects", async () => {
  const doc = createFakeDocument(true);
  const res = await writeToClipboard("Fallback text", {
    navigator: {
      clipboard: {
        writeText: async () => {
          const err = new Error("Permission denied");
          err.name = "NotAllowedError";
          throw err;
        },
      },
    },
    window: { isSecureContext: true },
    document: doc,
  });

  assert.equal(res.ok, true);
  assert.equal(res.method, "execCommand");
  assert.deepEqual(doc.execCalls, ["copy"]);
  assert.equal(doc.body._children.length, 0);
});

test("copyWithFeedback shows 2s confirmation, ARIA live announcement, and restores button", async () => {
  const doc = createFakeDocument(false);
  const btn = createFakeElement("button", {
    text: "Copy",
    attrs: { title: "Copy bullet", "aria-label": "Copy bullet" },
  });

  let scheduledDelay = null;
  let resetCallback = null;
  const fakeSetTimeout = (fn, ms) => {
    resetCallback = fn;
    scheduledDelay = ms;
    return 1;
  };

  let toastSuccess = null;
  const outcome = await copyWithFeedback(btn, "Implemented OAuth2 login flow.", {
    successMessage: "Copied!",
    setTimeoutFn: fakeSetTimeout,
    onSuccess: (msg) => {
      toastSuccess = msg;
    },
    deps: {
      navigator: { clipboard: { writeText: async () => {} } },
      window: { isSecureContext: true },
      document: doc,
    },
  });

  assert.equal(outcome.ok, true);
  assert.equal(scheduledDelay, 2000);
  assert.equal(toastSuccess, "Copied!");
  assert.equal(btn.dataset.copyState, "copied");
  assert.equal(btn.getAttribute("aria-label"), "Copied!");
  assert.equal(doc.getElementById("copySrLiveRegion").getAttribute("aria-live"), "polite");
  assert.equal(doc.getElementById("copySrLiveRegion").textContent, "Copied!");

  resetCallback();
  assert.equal(btn.getAttribute("aria-label"), "Copy bullet");
  assert.equal(btn.getAttribute("title"), "Copy bullet");
  assert.equal(btn.dataset.copyState, undefined);
});

test("copyWithFeedback reports helpful message when clipboard permission is denied", async () => {
  const doc = createFakeDocument(false);
  const btn = createFakeElement("button", {
    text: "Copy",
    attrs: { "aria-label": "Copy suggestion" },
  });

  let errorMsg = "";
  let deniedFlag = false;
  const outcome = await copyWithFeedback(btn, "Suggestion text", {
    setTimeoutFn: () => 1,
    onError: (msg, isDenied) => {
      errorMsg = msg;
      deniedFlag = isDenied;
    },
    deps: {
      navigator: {
        clipboard: {
          writeText: async () => {
            const err = new Error("Write permission denied");
            err.name = "NotAllowedError";
            throw err;
          },
        },
      },
      window: { isSecureContext: true },
      document: doc,
    },
  });

  assert.equal(outcome.ok, false);
  assert.equal(outcome.permissionDenied, true);
  assert.equal(deniedFlag, true);
  assert.match(errorMsg, /permission denied/i);
  assert.match(doc.getElementById("copySrLiveRegion").textContent, /permission denied/i);
});

test("copyToClipboard wrapper delegates cleanly via mocked globals", async () => {
  const prevNav = globalThis.navigator;
  const prevWin = globalThis.window;
  let copiedVal = "";
  Object.defineProperty(globalThis, "navigator", {
    value: { clipboard: { writeText: async (v) => { copiedVal = v; } } },
    configurable: true,
  });
  Object.defineProperty(globalThis, "window", {
    value: { isSecureContext: true },
    configurable: true,
  });
  try {
    const ok = await copyToClipboard("Action-oriented bullet");
    assert.equal(ok, true);
    assert.equal(copiedVal, "Action-oriented bullet");
  } finally {
    Object.defineProperty(globalThis, "navigator", { value: prevNav, configurable: true });
    Object.defineProperty(globalThis, "window", { value: prevWin, configurable: true });
  }
});

test("announceCopyStatus initializes polite live region safely", () => {
  const doc = createFakeDocument(false);
  announceCopyStatus("Copied feedback.", doc);
  const live = doc.getElementById("copySrLiveRegion");
  assert.equal(live.getAttribute("role"), "status");
  assert.equal(live.getAttribute("aria-live"), "polite");
  assert.equal(live.textContent, "Copied feedback.");
});
