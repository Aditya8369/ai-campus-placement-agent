/**
 * Offline queue for application tracker changes (#933).
 * Items live in localStorage under a per-student key and are removed once the
 * server confirms them. Creates carry a client id so a replay cannot duplicate.
 */
export function createTrackerQueue({
  userId,
  storage = globalThis.localStorage,
  fetchImpl = (...args) => globalThis.fetch(...args),
  getCsrfToken = () => "",
  locks = globalThis.navigator?.locks,
  onChange = () => {},
}) {
  const key = `tracker-queue:${userId}`;
  const sending = new Set();
  let flushing = false;

  function read() {
    try {
      const items = JSON.parse(storage.getItem(key) || "[]");
      return Array.isArray(items) ? items : [];
    } catch {
      return [];
    }
  }

  function write(items) {
    if (items.length === 0) storage.removeItem(key);
    else storage.setItem(key, JSON.stringify(items));
    onChange();
  }

  function newId() {
    return globalThis.crypto?.randomUUID?.() ||
      `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  }

  function patch(id, changes) {
    write(read().map((item) => (item.id === id ? { ...item, ...changes } : item)));
  }

  function remove(id) {
    write(read().filter((item) => item.id !== id));
  }

  /** Queue a change. Later changes to the same application merge into the waiting one. */
  function add(type, data, appId = null) {
    const items = read();
    const target = appId && items.find((item) => item.appId === appId && !sending.has(item.id));
    if (target) {
      // A full edit absorbs a status change and the other way round.
      target.type = target.type === "update" || type === "update" ? "update" : "status";
      target.data = { ...target.data, ...data };
      target.state = "waiting";
      delete target.error;
      write(items);
      return target.id;
    }
    const item = { id: newId(), type, appId, data: { ...data }, state: "waiting" };
    write([...items, item]);
    return item.id;
  }

  function edit(id, data) {
    const item = read().find((entry) => entry.id === id);
    if (!item || sending.has(id)) return false;
    patch(id, { data: { ...item.data, ...data }, state: "waiting", error: undefined });
    return true;
  }

  async function post(url, body) {
    const token = getCsrfToken();
    const response = await fetchImpl(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-Requested-With": "XMLHttpRequest",
        ...(token ? { "X-CSRFToken": token } : {}),
      },
      body: JSON.stringify(body),
    });
    let result = null;
    try {
      result = await response.json();
    } catch {
      // A login page or error page instead of JSON means the change was not saved.
    }
    if (!response.ok || !result?.success) {
      const reason = result?.error || result?.message || `Request failed (${response.status}). Sign in or reload, then retry.`;
      throw Object.assign(new Error(reason), { rejected: true });
    }
    return result;
  }

  async function sendItem(item) {
    const appUrl = `/api/applications/${encodeURIComponent(item.appId || "")}`;
    if (item.type === "status") {
      await post(`${appUrl}/status`, { ...item.data });
    } else if (item.type === "update") {
      await post(appUrl, { ...item.data });
    } else {
      const result = await post("/api/applications", {
        ...item.data,
        client_request_id: item.id,
        queued_for: userId,
      });
      // An earlier attempt reached the server: apply any edits made since then.
      if (result.duplicate) {
        await post(`/api/applications/${encodeURIComponent(result.app_id)}`, { ...item.data });
      }
    }
  }

  async function drain({ retryFailed }) {
    let synced = 0;
    for (const { id } of read()) {
      const item = read().find((entry) => entry.id === id);
      if (!item || (item.state === "failed" && !retryFailed)) continue;
      sending.add(id);
      onChange();
      try {
        await sendItem(item);
        sending.delete(id);
        remove(id);
        synced += 1;
      } catch (error) {
        sending.delete(id);
        if (!error.rejected) {
          onChange();
          break; // Still offline: keep everything waiting, in order.
        }
        patch(id, { state: "failed", error: error.message });
      }
    }
    return synced;
  }

  /** Send queued changes once, even when several tabs reconnect together. */
  async function flush({ retryFailed = false } = {}) {
    if (flushing) return 0;
    flushing = true;
    try {
      if (!locks?.request) return await drain({ retryFailed });
      return await locks.request(key, { ifAvailable: true }, (lock) => (lock ? drain({ retryFailed }) : 0));
    } finally {
      flushing = false;
    }
  }

  return {
    items: () => read().map((item) => ({ ...item, sending: sending.has(item.id) })),
    add,
    edit,
    remove: (id) => {
      if (sending.has(id)) return false;
      remove(id);
      return true;
    },
    flush,
  };
}
