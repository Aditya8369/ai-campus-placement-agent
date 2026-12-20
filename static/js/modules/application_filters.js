/**
 * Pure Application Tracker Filtering, Sorting & Summary Helpers (#2321)
 * Zero DOM dependencies — importable directly in Vitest and `applications.js`.
 */

export const STATUS_OPTIONS = [
  ["saved", "Saved"],
  ["applied", "Applied"],
  ["online_assessment", "Online Assessment"],
  ["interview", "Interview"],
  ["offer", "Offer"],
  ["rejected", "Rejected"],
];

/**
 * Escapes HTML special characters purely via string replacement (DOM-free).
 * @param {any} val
 * @returns {string}
 */
export function escapeHtmlText(val) {
  if (val === null || val === undefined) return "";
  return String(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * Filters applications by status and free-text query across company, role, notes, and location.
 * @param {Array<Record<string, any>>} applications
 * @param {{status?: string, searchQuery?: string}} [criteria]
 * @returns {Array<Record<string, any>>}
 */
export function filterApplications(applications, criteria = {}) {
  if (!Array.isArray(applications)) return [];
  const statusFilter = String(criteria.status || "all").trim().toLowerCase();
  const query = String(criteria.searchQuery || "").trim().toLowerCase();

  return applications.filter((item) => {
    if (!item || typeof item !== "object") return false;
    if (statusFilter && statusFilter !== "all") {
      const itemStatus = String(item.status || "").trim().toLowerCase();
      if (itemStatus !== statusFilter) return false;
    }
    if (query) {
      const haystack = [item.company, item.company_name, item.role, item.role_title, item.notes, item.location]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return true;
  });
}

/**
 * Returns a sorted shallow copy of applications by deadline, company, role, or status.
 * Missing deadlines always sort last in ascending mode.
 * @param {Array<Record<string, any>>} applications
 * @param {string} [sortBy="deadline"]
 * @param {string} [sortDir="asc"]
 */
export function sortApplications(applications, sortBy = "deadline", sortDir = "asc") {
  if (!Array.isArray(applications)) return [];
  const dir = String(sortDir).toLowerCase() === "desc" ? -1 : 1;
  const key = String(sortBy || "deadline").toLowerCase();

  return [...applications].sort((a, b) => {
    if (key === "deadline") {
      const da = a?.deadline || a?.deadline_date || "";
      const db = b?.deadline || b?.deadline_date || "";
      if (!da && !db) return 0;
      if (!da) return 1;
      if (!db) return -1;
      return da.localeCompare(db) * dir;
    }
    const fieldMap = {
      company: item => String(item?.company || item?.company_name || "").toLowerCase(),
      role: item => String(item?.role || item?.role_title || "").toLowerCase(),
      status: item => String(item?.status || "").toLowerCase(),
    };
    const getter = fieldMap[key] || fieldMap.company;
    return getter(a).localeCompare(getter(b)) * dir;
  });
}

/**
 * Counts applications marked due within 3 days.
 * @param {Array<Record<string, any>>} applications
 * @returns {number}
 */
export function computeUrgentCount(applications) {
  if (!Array.isArray(applications)) return 0;
  return applications.filter((a) => Boolean(a && a.is_due_within_3_days)).length;
}

/**
 * Computes filter summary counts and badge state cleanly.
 * @param {number} filteredCount
 * @param {number} unfilteredTotal
 * @param {string} statusFilter
 * @param {string} [searchQuery=""]
 */
export function buildFilterSummaryState(filteredCount, unfilteredTotal, statusFilter, searchQuery = "") {
  const safeFiltered = Math.max(0, Math.floor(Number(filteredCount) || 0));
  const normalizedStatus = String(statusFilter || "all").trim();
  const normalizedQuery = String(searchQuery || "").trim();
  const hasStatusFilter = Boolean(normalizedStatus && normalizedStatus.toLowerCase() !== "all");
  const isFiltered = hasStatusFilter || Boolean(normalizedQuery);
  const total = Math.max(Math.floor(Number(unfilteredTotal) || 0), safeFiltered);
  return {
    isFiltered,
    hasStatusFilter,
    filteredCount: safeFiltered,
    totalCount: total,
    statusFilter: hasStatusFilter ? normalizedStatus : "all",
    searchQuery: normalizedQuery,
  };
}
