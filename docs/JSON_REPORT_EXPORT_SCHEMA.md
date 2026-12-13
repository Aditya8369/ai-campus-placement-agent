# JSON Report Export Schema

Exported analysis reports (`Placement_Readiness_Report_*.json`) follow a versioned, stable JSON structure so students and external tools can reliably identify and reuse them.

## Top-Level Fields

| Field | Type | Description |
|---|---|---|
| `schema_version` | `string` | Semantic schema version (currently `"1.0"`). |
| `schema_id` | `string` | Canonical schema identifier (`"ai-campus-placement-agent/analysis-report/v1"`). |
| `version` | `string` | Legacy alias for `schema_version`. |
| `metadata` | `object` | Report context: `analysis_id`, `company_name`, `target_role`, `resume_filename`, `created_at`, and `exported_at` (UTC ISO 8601). |
| `score` | `number` | Top-level ATS/readiness score (`0–100`). |
| `scores` | `object` | Detailed score breakdown (`ats_score`, `job_match_percentage`, etc.). |
| `summary` | `string` | Executive summary of the evaluation. |
| `overall_recommendation` | `string` | Overall readiness recommendation. |
| `suggestions` | `array` | Actionable improvement suggestions. |
| `skill_gaps` | `array` | Identified missing skills and gap details. |
| `interview_tips` | `array` | Company- and role-specific interview preparation tips. |

## Example

```json
{
  "schema_version": "1.0",
  "schema_id": "ai-campus-placement-agent/analysis-report/v1",
  "version": "1.0",
  "metadata": {
    "analysis_id": "ana-123456",
    "company_name": "Google",
    "target_role": "Software Engineer",
    "resume_filename": "resume.pdf",
    "created_at": "2026-12-12T07:00:00+00:00",
    "exported_at": "2026-12-12T08:00:00+00:00"
  },
  "score": 82,
  "scores": { "ats_score": 82, "job_match_percentage": 78 },
  "summary": "Strong backend fundamentals with minor cloud deployment gaps.",
  "overall_recommendation": "Ready for technical rounds with targeted prep.",
  "suggestions": [],
  "skill_gaps": [],
  "interview_tips": []
}
```
