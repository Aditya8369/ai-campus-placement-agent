/**
 * Browser-only OA Coding Sandbox Runner
 * Executes user JavaScript inside an isolated Web Worker with hard timeout termination.
 * User code NEVER executes on the server and cannot access DOM or network APIs.
 */
(function () {
  function buildWorkerSource(userCode, fnName, testCases) {
    return `
      "use strict";
      self.fetch = undefined;
      self.XMLHttpRequest = undefined;
      self.WebSocket = undefined;
      self.importScripts = undefined;

      self.onmessage = function () {
        try {
          const fn = (function() {
            ${userCode}
            return typeof ${fnName} === "function" ? ${fnName} : null;
          })();
          if (!fn) {
            self.postMessage({ error: "Function '${fnName}' not found." });
            return;
          }
          const cases = ${JSON.stringify(testCases)};
          const t0 = performance.now();
          const results = cases.map((tc, idx) => {
            try {
              const actual = fn.apply(null, JSON.parse(JSON.stringify(tc.args)));
              const passed = JSON.stringify(actual) === JSON.stringify(tc.expected);
              return {
                index: idx + 1,
                hidden: Boolean(tc.hidden),
                passed: passed,
                args: tc.hidden ? null : tc.args,
                expected: tc.hidden ? null : tc.expected,
                actual: tc.hidden ? null : actual,
                error: null
              };
            } catch (err) {
              return {
                index: idx + 1,
                hidden: Boolean(tc.hidden),
                passed: false,
                args: tc.hidden ? null : tc.args,
                expected: tc.hidden ? null : tc.expected,
                actual: null,
                error: err && err.message ? err.message : String(err)
              };
            }
          });
          const elapsedMs = Math.max(0, performance.now() - t0);
          self.postMessage({ results: results, elapsedMs: elapsedMs });
        } catch (err) {
          self.postMessage({ error: err && err.message ? err.message : String(err) });
        }
      };
    `;
  }

  function runInSandboxWorker(userCode, fnName, testCases, timeLimitMs) {
    return new Promise((resolve) => {
      const source = buildWorkerSource(userCode, fnName, testCases);
      const blob = new Blob([source], { type: "application/javascript" });
      const blobUrl = URL.createObjectURL(blob);
      const worker = new Worker(blobUrl);
      let settled = false;

      const timer = setTimeout(() => {
        if (settled) return;
        settled = true;
        worker.terminate();
        URL.revokeObjectURL(blobUrl);
        resolve({
          timedOut: true,
          elapsedMs: timeLimitMs,
          error: `Time limit exceeded (${timeLimitMs} ms). Execution stopped.`,
          results: [],
        });
      }, timeLimitMs);

      worker.onmessage = (e) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        worker.terminate();
        URL.revokeObjectURL(blobUrl);
        resolve({ timedOut: false, ...(e.data || {}) });
      };

      worker.onerror = (err) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        worker.terminate();
        URL.revokeObjectURL(blobUrl);
        resolve({
          timedOut: false,
          elapsedMs: 0,
          error: err.message || "Syntax or runtime error in code.",
          results: [],
        });
      };

      worker.postMessage("run");
    });
  }

  window.OASandboxRunner = {
    runInSandboxWorker: runInSandboxWorker,
  };
})();
