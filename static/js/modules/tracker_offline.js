/** Application tracker UI for changes made while offline (#933). */
import { createTrackerQueue } from "./tracker_queue.js";

const panel = document.getElementById("offlineQueuePanel");

if (panel) {
  const list = document.getElementById("offlineQueueList");
  const retryButton = document.getElementById("btnRetryQueue");
  const newForm = document.getElementById("newAppForm");
  const editableFields = [
    ["company_name", "Company"],
    ["role_title", "Role"],
    ["status", "Status"],
    ["notes", "Notes"],
  ];
  let editingId = null;

  const queue = createTrackerQueue({
    userId: panel.dataset.studentId || "default_student",
    getCsrfToken: () => document.querySelector('meta[name="csrf-token"]')?.content || "",
    onChange: render,
  });

  function button(label, style, onClick, disabled = false) {
    const element = document.createElement("button");
    element.type = "button";
    element.className = `btn btn-sm ${style} ms-2`;
    element.textContent = label;
    element.disabled = disabled;
    element.addEventListener("click", onClick);
    return element;
  }

  function savedApplication(appId) {
    try {
      const saved = JSON.parse(document.getElementById("applicationsDataJson")?.textContent || "[]");
      return saved.find((entry) => String(entry.id) === String(appId)) || {};
    } catch {
      return {};
    }
  }

  function describe(item) {
    const action = { create: "New application", update: "Edit", status: "Status change" }[item.type];
    const record = { ...savedApplication(item.appId), ...item.data };
    const subject = [record.company_name, record.role_title, record.status].filter(Boolean).join(", ");
    const state = item.sending ? "Sending..." : item.state === "failed" ? `Failed: ${item.error}` : "Waiting for connection";
    return `${action}: ${subject} (${state})`;
  }

  function editor(item) {
    const form = document.createElement("form");
    form.className = "row g-2 mt-1";
    editableFields
      .filter(([name]) => item.type !== "status" || name === "status")
      .forEach(([name, label]) => {
        let input;
        if (name === "status") {
          input = document.getElementById("editStatus").cloneNode(true);
          input.removeAttribute("id");
        } else {
          input = document.createElement("input");
          input.type = "text";
          input.required = name !== "notes";
        }
        input.name = name;
        input.value = item.data[name] || savedApplication(item.appId)[name] || "";
        input.className = "form-control form-control-sm";
        input.setAttribute("aria-label", label);
        input.placeholder = label;
        const column = document.createElement("div");
        column.className = "col-md-3";
        column.appendChild(input);
        form.appendChild(column);
      });
    const save = document.createElement("button");
    save.type = "submit";
    save.className = "btn btn-sm btn-primary col-auto";
    save.textContent = "Save queued change";
    form.appendChild(save);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      editingId = null;
      queue.edit(item.id, Object.fromEntries(new FormData(form)));
      render();
      sync();
    });
    return form;
  }

  function render() {
    const items = queue.items();
    panel.classList.toggle("d-none", items.length === 0);
    retryButton.classList.toggle("d-none", !items.some((item) => item.state === "failed"));
    list.replaceChildren(
      ...items.map((item) => {
        const row = document.createElement("li");
        row.className = "list-group-item";
        const text = document.createElement("span");
        text.textContent = describe(item);
        row.append(
          text,
          button("Edit", "btn-outline-secondary", () => {
            editingId = item.id;
            render();
          }, item.sending),
          button("Remove", "btn-outline-danger", () => queue.remove(item.id), item.sending),
        );
        if (editingId === item.id && !item.sending) row.appendChild(editor(item));
        return row;
      }),
    );
  }

  async function sync(options) {
    if (!navigator.onLine || editingId) return;
    const synced = await queue.flush(options);
    if (synced > 0 && queue.items().length === 0) window.location.reload();
  }

  function hideModal(id) {
    const element = document.getElementById(id);
    if (element) window.bootstrap?.Modal.getInstance(element)?.hide();
  }

  newForm?.addEventListener("submit", (event) => {
    if (navigator.onLine) return;
    event.preventDefault();
    const data = Object.fromEntries(new FormData(newForm));
    delete data.csrf_token;
    delete data.student_id;
    queue.add("create", data);
    newForm.reset();
    hideModal("newApplicationModal");
  });

  retryButton.addEventListener("click", () => sync({ retryFailed: true }));
  window.addEventListener("online", () => sync());
  window.addEventListener("storage", render);

  // Used by the page's own save handlers when a request cannot be sent.
  window.trackerOffline = {
    queue(type, data, appId) {
      queue.add(type, data, appId);
      hideModal("editAppModal");
    },
  };

  render();
  sync();
}
