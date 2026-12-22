import assert from "node:assert/strict";
import test from "node:test";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const TableDensity = require("../../static/js/table_density.js");

function makeMemoryStorage() {
  const store = new Map();
  return {
    getItem(key) {
      return store.has(key) ? store.get(key) : null;
    },
    setItem(key, val) {
      store.set(key, String(val));
    },
  };
}

function makeFakeDoc({ serverDensity = "comfortable", student = "guest" } = {}) {
  const attrs = {
    "data-table-density": serverDensity,
    "data-density-student": student,
  };
  const classes = new Set();
  const events = [];
  return {
    events,
    documentElement: {
      getAttribute(name) {
        return Object.prototype.hasOwnProperty.call(attrs, name) ? attrs[name] : null;
      },
      setAttribute(name, value) {
        attrs[name] = String(value);
      },
      classList: {
        toggle(cls, force) {
          if (force) classes.add(cls);
          else classes.delete(cls);
        },
        contains(cls) {
          return classes.has(cls);
        },
      },
    },
    querySelectorAll() {
      return [];
    },
    querySelector() {
      return null;
    },
    dispatchEvent(evt) {
      events.push(evt);
    },
  };
}

test("normalizeDensity defaults safely to comfortable", () => {
  assert.equal(TableDensity.normalizeDensity("compact"), "compact");
  assert.equal(TableDensity.normalizeDensity(" COMPACT "), "compact");
  assert.equal(TableDensity.normalizeDensity("comfortable"), "comfortable");
  assert.equal(TableDensity.normalizeDensity("unknown"), "comfortable");
  assert.equal(TableDensity.normalizeDensity(null), "comfortable");
});

test("resolveInitialDensity prefers signed-in server choice and guest storage", () => {
  assert.equal(
    TableDensity.resolveInitialDensity("comfortable", "compact", "student_42"),
    "comfortable"
  );
  assert.equal(
    TableDensity.resolveInitialDensity("compact", "comfortable", "student_42"),
    "compact"
  );
  assert.equal(TableDensity.resolveInitialDensity("comfortable", "compact", "guest"), "compact");
  assert.equal(TableDensity.resolveInitialDensity(null, null, "guest"), "comfortable");
});

test("setDensity and toggleDensity isolate localStorage keys per student", () => {
  const storage = makeMemoryStorage();
  const docA = makeFakeDoc({ serverDensity: "comfortable", student: "stu_a" });
  const docB = makeFakeDoc({ serverDensity: "comfortable", student: "stu_b" });

  TableDensity.setDensity("compact", { document: docA, storage, skipSync: true });
  assert.equal(docA.documentElement.getAttribute("data-table-density"), "compact");
  assert.equal(storage.getItem("placement_table_density_v1:stu_a"), "compact");
  assert.equal(storage.getItem("placement_table_density_v1:stu_b"), null);

  assert.equal(TableDensity.applyInitialDensity(docB, storage), "comfortable");
  assert.equal(
    TableDensity.toggleDensity({ document: docA, storage, skipSync: true }),
    "comfortable"
  );
});
