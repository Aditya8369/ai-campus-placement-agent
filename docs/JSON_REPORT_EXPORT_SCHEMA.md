# JSON Export Formats & Versioning Policy

Exported JSON files (`Placement_Readiness_Report_*.json`, `placement_data_export_*.json`, `Mock_Interview_*.json`, coding solution exports, referral/journal/offer exports) follow explicit, schema-validated structures so students and external scripts can depend on them safely.

## JSON Schema Files & Current Versions

| Export Type | Source | JSON Schema File | `schema_version` |
|---|---|---|---|
| Placement Readiness Report | `utils/analysis_export_service.py` | [`data/schemas/analysis_report_export.schema.json`](../data/schemas/analysis_report_export.schema.json) | `"1.0"` |
| Student Personal Data Package | `utils/student_data_exporter.py` | [`data/schemas/student_data_export.schema.json`](../data/schemas/student_data_export.schema.json) | `"1.0.0"` |
| Mock Interview Transcript | `routes/interview.py` (`export_interview_json`) | [`data/schemas/interview_export.schema.json`](../data/schemas/interview_export.schema.json) | `"1.0"` |
| Coding Practice Solutions | `utils/coding_export_service.py` | [`data/schemas/coding_solutions_export.schema.json`](../data/schemas/coding_solutions_export.schema.json) | `"1.0"` |

All other standalone JSON exports (referral logs, question journals, and offer clause checklists) also include a top-level `schema_version` field.

## Versioning Policy

1. **Always include `schema_version`**: Every exported JSON root object MUST contain a non-empty `schema_version` string so downstream scripts can verify compatibility before parsing.
2. **Non-breaking (additive) changes**: Adding a new optional top-level or nested field preserves existing integrations and does not require a breaking version bump, though the corresponding `.schema.json` file should still be kept up to date.
3. **Breaking changes require a version bump and changelog entry**: Any change that removes or renames a required field, adds a new required field, changes a property type, or changes value semantics **MUST**:
   - Bump `schema_version` (for example, `"1.0"` -> `"2.0"` or `"1.0.0"` -> `"2.0.0"`).
   - Update the matching JSON Schema file under `data/schemas/*.schema.json`.
   - Document the migration in `CHANGELOG.md` referencing the bumped `schema_version`.
   - Pass automated schema validation in `tests/test_json_export_schema_2006.py`.

## Analysis Report Top-Level Fields (`schema_version`: `"1.0"`)

| Field | Type | Description |
|---|---|---|
| `schema_version` | `string` | Export schema version (`"1.0"`). |
| `schema_id` | `string` | Canonical schema identifier (`"ai-campus-placement-agent/analysis-report/v1"`). |
| `version` | `string` | Legacy alias for `schema_version`. |
| `metadata` | `object` | Report context: `analysis_id`, `company_name`, `target_role`, `resume_filename`, `created_at`, and `exported_at` (UTC ISO 8601). |
| `score` | `number` | Top-level ATS/readiness score (`0–100`). |
| `scores` | `object` | Score breakdown (`ats_score`, `job_match_score`, `readiness_verdict`, `breakdown`). |
| `summary` | `string` | Executive summary of the evaluation. |
| `overall_recommendation` | `string` | Overall readiness recommendation. |
| `suggestions` | `object` | Grouped suggestions (`strengths`, `weaknesses`, `grammar_suggestions`, `formatting_suggestions`, `resume_changes`, `general_recommendations`). |
| `skill_gaps` | `array` | Missing skills with priority, importance, and learning estimates. |
| `interview_tips` | `object` | Tips, questions, interview rounds, and elevator pitch guidance. |
| `learning_roadmap` | `array` | Week-by-week preparation topics and tasks. |
| `advisories` | `array` | Advisory conflict notes detected during evaluation. |

## Example (`analysis_report_export.schema.json`)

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
  "scores": {
    "ats_score": 82,
    "job_match_score": 78,
    "readiness_verdict": "Interview Ready",
    "breakdown": { "contact_info": 100, "formatting": 82, "experience": 82, "skills": 78 }
  },
  "summary": "Strong backend fundamentals with minor cloud deployment gaps.",
  "overall_recommendation": "Ready for technical rounds with targeted prep.",
  "suggestions": {
    "strengths": [],
    "weaknesses": [],
    "grammar_suggestions": [],
    "formatting_suggestions": [],
    "resume_changes": [],
    "general_recommendations": []
  },
  "skill_gaps": [],
  "interview_tips": {
    "preparation_tips": [],
    "questions": [],
    "interview_rounds": [],
    "elevator_pitch_guidance": "Lead with your core technical competencies."
  },
  "learning_roadmap": [],
  "advisories": []
}
```
