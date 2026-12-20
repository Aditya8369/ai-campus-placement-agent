import { describe, expect, it } from "vitest";

import {
  buildFilterSummaryState,
  computeUrgentCount,
  escapeHtmlText,
  filterApplications,
  sortApplications,
} from "../../../static/js/modules/application_filters.js";

const SAMPLE_APPS = [
  {
    id: "1",
    company: "Stripe",
    role: "Backend Engineer",
    status: "interview",
    deadline: "2026-10-15",
    notes: "Prepare system design",
    is_due_within_3_days: true,
  },
  {
    id: "2",
    company: "Acme Corp",
    role: "Frontend Intern",
    status: "applied",
    deadline: "2026-10-10",
    notes: "React + TypeScript",
    is_due_within_3_days: false,
  },
  {
    id: "3",
    company: "Beta Labs",
    role: "Data Analyst",
    status: "applied",
    deadline: "",
    notes: "SQL screen",
    is_due_within_3_days: false,
  },
];

describe("application_filters pure utilities", () => {
  it("escapes unsafe HTML entities safely", () => {
    expect(escapeHtmlText('<script>alert("xss")</script>')).toBe(
      "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;"
    );
    expect(escapeHtmlText(null)).toBe("");
    expect(escapeHtmlText("A & B's")).toBe("A &amp; B&#39;s");
  });

  it("filters applications by status and case-insensitive search query", () => {
    expect(filterApplications(SAMPLE_APPS, { status: "all" }).length).toBe(3);
    expect(filterApplications(SAMPLE_APPS, { status: "applied" }).map((a) => a.id)).toEqual(["2", "3"]);
    expect(filterApplications(SAMPLE_APPS, { status: "applied", searchQuery: "REACT" }).map((a) => a.id)).toEqual(["2"]);
    expect(filterApplications(SAMPLE_APPS, { searchQuery: "stripe" }).map((a) => a.id)).toEqual(["1"]);
    expect(filterApplications(null)).toEqual([]);
  });

  it("sorts applications by deadline keeping empty deadlines last and by company", () => {
    const byDeadlineAsc = sortApplications(SAMPLE_APPS, "deadline", "asc").map((a) => a.id);
    expect(byDeadlineAsc).toEqual(["2", "1", "3"]);

    const byCompanyDesc = sortApplications(SAMPLE_APPS, "company", "desc").map((a) => a.company);
    expect(byCompanyDesc).toEqual(["Stripe", "Beta Labs", "Acme Corp"]);
  });

  it("computes urgent counts and filter summary banner state", () => {
    expect(computeUrgentCount(SAMPLE_APPS)).toBe(1);
    expect(computeUrgentCount(undefined)).toBe(0);

    const unfiltered = buildFilterSummaryState(3, 3, "all", "");
    expect(unfiltered.isFiltered).toBe(false);
    expect(unfiltered.hasStatusFilter).toBe(false);

    const filtered = buildFilterSummaryState(1, 3, "interview", "stripe");
    expect(filtered.isFiltered).toBe(true);
    expect(filtered.hasStatusFilter).toBe(true);
    expect(filtered.totalCount).toBe(3);
  });
});
