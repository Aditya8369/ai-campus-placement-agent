/**
 * Lets tabs of the same signed-in user see each other's running analyses (#932).
 * Nothing is stored: a running tab sends a heartbeat, so a closed or crashed tab
 * drops out on its own after `ttlMs` and can never leave the page locked.
 */
export function createTabLock({
  scope = "guest",
  Channel = globalThis.BroadcastChannel,
  heartbeatMs = 2000,
  ttlMs = 7000,
  now = () => Date.now(),
  onChange = () => {},
  onCancelRequest = () => {},
} = {}) {
  const tabId = `${now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  const channel = typeof Channel === "function" ? new Channel(`analysis-run:${scope}`) : null;
  const others = new Map(); // tab id -> { seen, cancellable }
  const accepted = new Set(); // tabs the user chose to run alongside
  let running = false;
  let cancellable = false;
  let heartbeat = null;
  let sweeper = null;

  function post(type, extra = {}) {
    channel?.postMessage({ type, tabId, ...extra });
  }

  function announce() {
    if (running) post("running", { cancellable });
  }

  function emit() {
    const blocking = [...others].filter(([id]) => !accepted.has(id));
    onChange({
      blocked: blocking.length > 0,
      cancellable: blocking.some(([, info]) => info.cancellable),
    });
  }

  function stopSweeping() {
    clearInterval(sweeper);
    sweeper = null;
  }

  function sweep() {
    let changed = false;
    for (const [id, info] of others) {
      if (now() - info.seen > ttlMs) {
        others.delete(id);
        changed = true;
      }
    }
    if (others.size === 0 && sweeper !== null) stopSweeping();
    if (changed) emit();
  }

  function release() {
    clearInterval(heartbeat);
    heartbeat = null;
    if (!running) return;
    running = false;
    post("done");
  }

  if (channel) {
    channel.onmessage = ({ data }) => {
      if (!data || data.tabId === tabId) return;
      if (data.type === "who") {
        announce();
      } else if (data.type === "running") {
        const known = others.get(data.tabId);
        others.set(data.tabId, { seen: now(), cancellable: Boolean(data.cancellable) });
        if (sweeper === null) sweeper = setInterval(sweep, 1000);
        if (!known || known.cancellable !== Boolean(data.cancellable)) emit();
      } else if (data.type === "done") {
        if (others.delete(data.tabId)) emit();
      } else if (data.type === "cancel" && data.target === tabId && running) {
        onCancelRequest();
      }
    };
    post("who");
  }

  return {
    isBlocked() {
      sweep();
      return [...others.keys()].some((id) => !accepted.has(id));
    },
    start() {
      running = true;
      cancellable = false;
      announce();
      clearInterval(heartbeat);
      heartbeat = setInterval(announce, heartbeatMs);
    },
    setCancellable() {
      cancellable = true;
      announce();
    },
    release,
    continueAnyway() {
      for (const id of others.keys()) accepted.add(id);
      emit();
    },
    cancelOthers() {
      for (const [id, info] of others) {
        if (info.cancellable) post("cancel", { target: id });
      }
    },
    close() {
      release();
      stopSweeping();
      channel?.close();
    },
  };
}
