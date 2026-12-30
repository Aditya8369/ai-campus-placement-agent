
# AI Prompt Catalog & Maintenance Guide

This document is the central reference for all AI prompts used by the AI Campus Placement Agent.

It explains each prompt's purpose, required inputs, expected output structure, known failure modes, and versioning requirements.

Prompt templates are stored in [`prompts/`](../prompts/) and loaded through [`utils/prompt_loader.py`](../utils/prompt_loader.py).

---

## Table of Contents

1. [Prompt Architecture](#prompt-architecture)
2. [Registered Prompt Templates](#registered-prompt-templates)
3. [Inline Code Prompts](#inline-code-prompts)
4. [Output Validation Guidelines](#output-validation-guidelines)
5. [Known Failure Modes](#known-failure-modes)
6. [Rules for Changing an Existing Prompt](#rules-for-changing-an-existing-prompt)
7. [Regression Testing](#regression-testing)
8. [Template for Documenting New Prompts](#template-for-documenting-new-prompts)

---

## Prompt Architecture

The application uses reusable prompt templates instead of maintaining all AI instructions directly inside application routes.

| Component | Responsibility |
|---|---|
| `prompts/*.txt` | Stores reusable AI prompt templates |
| `prompts.py` | Provides prompt registry and rendering facade |
| `utils/prompt_loader.py` | Loads templates and resolves required placeholders |
| `utils/prompt_security.py` | Provides prompt security and input-handling protections |
| `agents/coordinator.py` | Coordinates resume and job-match analysis |
| `agents/coordinator_schema.py` | Defines coordinator response structure |
| `utils/prompt_eval_runner.py` | Supports prompt evaluation and regression checks |

### Prompt Versioning

Each prompt template should declare a version using:

`# version: X.Y.Z`

Use semantic versioning:

- **PATCH:** Wording clarification or non-breaking instruction improvement.
- **MINOR:** Addition of backward-compatible optional output fields.
- **MAJOR:** Breaking changes to required inputs, output structure, or behavior.

The catalog version must always match the version declared in the corresponding prompt file.

---

## Registered Prompt Templates

The following entries describe the prompt templates currently maintained in `prompts/`.

### `analysis`

- **File:** `prompts/analysis.txt`
- **Version:** `1.1.0`
- **Purpose:** Performs comprehensive resume analysis against an optional job description and company profile.
- **Required Inputs:** `company_name`, `company_details`, `job_description`, `resume_text`
- **Expected Output Schema:** JSON object containing:
  - `resume_analysis`: ATS score, summary, strengths, weaknesses, grammar suggestions, formatting suggestions, project feedback, experience feedback, missing skills, and overall recommendation.
  - `job_match`: Match percentage, matched skills, required certifications, recommended improvements, top resume changes, and skill gap.
  - `interview_questions`
  - `learning_roadmap`
- **Known Failure Modes:** Malformed or truncated JSON for lengthy resumes; unavailable AI services may trigger a basic analysis fallback.
- **Recovery:** Use `analysis_json_retry` when the response cannot be parsed.

### `analysis_json_retry`

- **File:** `prompts/analysis_json_retry.txt`
- **Version:** `1.1.0`
- **Purpose:** Repairs malformed JSON returned by the main analysis prompt.
- **Required Inputs:** `original_prompt`
- **Expected Output Schema:** A valid JSON object conforming to the main analysis response structure.
- **Known Failure Modes:** Markdown code fences, missing fields, and repeated malformed output.

### `bullet_optimizer`

- **File:** `prompts/bullet_optimizer.txt`
- **Version:** `1.0.0`
- **Purpose:** Improves a single resume bullet with three alternative writing styles.
- **Required Inputs:** `original_bullet`, `company_name`, `role_target`, `context`
- **Expected Output Schema:** JSON object containing a `rewrites` array. Each item includes `flavor_id`, `rewritten_bullet`, `impact_score_boost`, and `explanation`.
- **Known Failure Modes:** Invented achievements or unsupported numerical improvements.
- **Recovery:** Preserve placeholders such as `[X%]` where actual metrics are unavailable.

### `bullet_rewrite`

- **File:** `prompts/bullet_rewrite.txt`
- **Version:** `1.0.0`
- **Purpose:** Rewrites multiple resume bullets using an Action + Task + Result structure.
- **Required Inputs:** `target_role`, `company_name`, `bullets_json`
- **Expected Output Schema:** JSON object containing a `rewrites` array with `original_bullet`, `action_verb`, `technology_used`, `task`, `measurable_result`, and `suggested_rewrite`.
- **Known Failure Modes:** Missing rewritten items or introducing technologies not present in the candidate's information.

### `coding_eval`

- **File:** `prompts/coding_eval.txt`
- **Version:** `1.0.0`
- **Purpose:** Evaluates submitted source code against a coding problem and its test cases.
- **Required Inputs:** `problem_title`, `problem_description`, `constraints`, `test_cases`, `language`, `candidate_code`
- **Expected Output Schema:** JSON object containing:
  - `correctness_score`
  - `code_quality_score`
  - `all_passed`
  - `test_case_results`
  - `time_complexity`
  - `time_complexity_explanation`
  - `space_complexity`
  - `space_complexity_explanation`
  - `optimization_suggestions`
  - `feedback`
- **Known Failure Modes:** Incorrect simulated execution results, especially for recursion and floating-point edge cases.

### `coding_problem`

- **File:** `prompts/coding_problem.txt`
- **Version:** `1.0.0`
- **Purpose:** Generates data structures and algorithms problems for campus placement preparation.
- **Required Inputs:** `company_name`, `difficulty`, `category`
- **Expected Output Schema:** JSON object containing `title`, `difficulty`, `category`, `company`, `description`, `input_format`, `output_format`, `constraints`, `examples`, `starter_code`, and `test_cases`.
- **Known Failure Modes:** Incomplete starter code or inconsistent examples.

### `cover_letter`

- **File:** `prompts/cover_letter.txt`
- **Version:** `1.1.0`
- **Purpose:** Creates a tailored cover letter based on a student's resume and job description.
- **Required Inputs:** `resume_text`, `job_description`, `company_name`, `role_title`, `tone`
- **Expected Output Schema:** JSON object containing `cover_letter`, `matched_skills`, `paragraph_count`, `word_count`, `tone`, and `company_name`.
- **Known Failure Modes:** Unsupported candidate qualifications or incorrect paragraph count.

### `follow_up_note`

- **File:** `prompts/follow_up_note.txt`
- **Version:** `1.0.0`
- **Purpose:** Creates a professional post-interview thank-you or follow-up message.
- **Required Inputs:** `company_name`, `role_title`, `note_type`, `note_type_label`, `interview_detail`, `detail_instruction`
- **Expected Output Schema:** Plain-text email or message body.
- **Known Failure Modes:** Generic wording when interview details are unavailable.

### `gd_evaluation`

- **File:** `prompts/gd_evaluation.txt`
- **Version:** `1.0.0`
- **Purpose:** Evaluates a student's group discussion opening or rebuttal.
- **Required Inputs:** `category`, `topic_title`, `topic_description`, `contribution_type`, `word_count`, `contribution_text`
- **Expected Output Schema:** JSON object containing `overall_score`, `scores`, `criteria_feedback`, `strengths`, `improvements`, `stronger_opening`, `missed_counterpoint`, and `summary_verdict`.
- **Known Failure Modes:** Over-penalizing short contributions.

### `hr_answer_review`

- **File:** `prompts/hr_answer_review.txt`
- **Version:** `1.1.0`
- **Purpose:** Reviews prepared HR interview answers for clarity, length, and potential concerns.
- **Required Inputs:** `candidate_submission_json`
- **Expected Output Schema:** JSON object containing `clarity_score`, `clarity_feedback`, `length_assessment`, `length_feedback`, `red_flags_detected`, `strengths`, and `suggestions`.
- **Known Failure Modes:** Empty strengths for very short answers.

### `interview_eval`

- **File:** `prompts/interview_eval.txt`
- **Version:** `1.0.0`
- **Purpose:** Evaluates mock interview answers for communication, technical accuracy, clarity, and STAR structure.
- **Required Inputs:** `question_type`, `question`, `candidate_answer`
- **Expected Output Schema:** JSON object containing `confidence_score`, `communication_score`, `technical_accuracy`, `verbal_clarity_score`, `filler_words_detected`, `filler_word_count`, `clarity`, `structure`, `relevance`, `tip`, `star_analysis`, `star_method_analysis`, `used_star`, and `feedback`.
- **Known Failure Modes:** Applying STAR scoring to technical questions where STAR is not relevant.

### `linkedin_assets`

- **File:** `prompts/linkedin_assets.txt`
- **Version:** `1.0.0`
- **Purpose:** Generates LinkedIn profile assets from candidate resume information.
- **Required Inputs:** `target_role`, `resume_text`
- **Expected Output Schema:** JSON object containing `headline_options`, `about_section`, and `recruiter_keywords`.
- **Known Failure Modes:** Headlines exceeding platform character limits.

### `linkedin_recommendations`

- **File:** `prompts/linkedin_recommendations.txt`
- **Version:** `1.0.0`
- **Purpose:** Provides LinkedIn headline rewrites and profile improvement recommendations.
- **Required Inputs:** `target_role`, `headline`, `about`, `experience`, `skills`
- **Expected Output Schema:** JSON object containing `headline_rewrites` and `suggestions`.
- **Known Failure Modes:** Generic recommendations when profile information is incomplete.

### `outreach`

- **File:** `prompts/outreach.txt`
- **Version:** `1.0.0`
- **Purpose:** Creates tailored cover letters, LinkedIn InMail messages, cold emails, and subject lines.
- **Required Inputs:** `company_name`, `role_title`, `tone`, `company_details`, `job_description`, `matched_skills`, `strengths`, `resume_summary`, `ats_score`, `experience_context`
- **Expected Output Schema:** JSON object containing `tone`, `role_title`, `company_name`, `cover_letter`, `linkedin_inmail`, `cold_email`, `subject_lines`, and `key_highlights`.
- **Known Failure Modes:** Excessively long outreach messages or generic company references.

### `project_deep_dive_eval`

- **File:** `prompts/project_deep_dive_eval.txt`
- **Version:** `1.0.0`
- **Purpose:** Evaluates a candidate's technical explanation of a resume project.
- **Required Inputs:** `project_title`, `tech_stack`, `project_description`, `question`, `candidate_answer`
- **Expected Output Schema:** JSON object containing `clarity_score`, `depth_score`, `consistency_score`, `overall_score`, `is_consistent`, `tip`, `feedback`, `clarity_feedback`, `depth_feedback`, and `consistency_feedback`.
- **Known Failure Modes:** Incorrectly flagging valid technical elaborations as inconsistent.

### `project_deep_dive_questions`

- **File:** `prompts/project_deep_dive_questions.txt`
- **Version:** `1.0.0`
- **Purpose:** Generates technical interview questions based on a candidate's project.
- **Required Inputs:** `company_name`, `project_title`, `tech_stack`, `project_description`
- **Expected Output Schema:** JSON object containing a `questions` array with `category` and `question`.
- **Known Failure Modes:** Generating fewer than five questions when project details are sparse.

### `section_retry_interview_questions`

- **File:** `prompts/section_retry_interview_questions.txt`
- **Version:** `1.1.0`
- **Purpose:** Regenerates the interview questions section of a partial resume analysis.
- **Required Inputs:** `company_name`, `target_role`, `job_description`, `resume_text`
- **Expected Output Schema:** JSON object containing `interview_questions`, with each item containing `category`, `difficulty`, `question`, and `expected_focus`.
- **Known Failure Modes:** Missing difficulty or expected-focus fields.

### `section_retry_job_match`

- **File:** `prompts/section_retry_job_match.txt`
- **Version:** `1.1.0`
- **Purpose:** Regenerates the job-match section when the original analysis is incomplete.
- **Required Inputs:** `company_name`, `target_role`, `job_description`, `resume_text`
- **Expected Output Schema:** JSON object containing `match_percentage`, `matched_keywords`, `missing_keywords`, and `resume_changes`.
- **Known Failure Modes:** Returning percentages as strings instead of numbers.

### `section_retry_roadmap`

- **File:** `prompts/section_retry_roadmap.txt`
- **Version:** `1.1.0`
- **Purpose:** Regenerates the learning roadmap section of a resume analysis.
- **Required Inputs:** `company_name`, `target_role`, `job_description`, `resume_text`
- **Expected Output Schema:** JSON object containing `learning_roadmap`, with week, estimated hours, topics, coding practice, mini projects, interview questions, and revision tasks.
- **Known Failure Modes:** Incomplete roadmap weeks or missing estimated hours.

### `section_retry_skill_gaps`

- **File:** `prompts/section_retry_skill_gaps.txt`
- **Version:** `1.1.0`
- **Purpose:** Regenerates the skill-gap section of a partial resume analysis.
- **Required Inputs:** `company_name`, `target_role`, `job_description`, `resume_text`
- **Expected Output Schema:** JSON object containing `skill_gaps`, with skill, importance, learning time, priority, learning resource, and project suggestion.
- **Known Failure Modes:** Incorrectly identifying existing skills as missing because of naming differences.

### `self_intro`

- **File:** `prompts/self_intro.txt`
- **Version:** `1.0.0`
- **Purpose:** Generates self-introduction scripts for different interview durations.
- **Required Inputs:** `company_name`, `role_title`, `candidate_name`, `skills`, `strengths`, `resume_summary`, `experience_context`, `company_details`
- **Expected Output Schema:** JSON object containing `candidate_name`, `role_title`, `company_name`, and `scripts` for 30-, 60-, and 90-second introductions.
- **Known Failure Modes:** Script lengths exceeding the intended speaking duration.

### `self_intro_practice`

- **File:** `prompts/self_intro_practice.txt`
- **Version:** `1.0.0`
- **Purpose:** Evaluates a practiced self-introduction for structure, clarity, and length.
- **Required Inputs:** `company_name`, `role_title`, `resume_context`, `practice_text`, `word_count`, `estimated_speaking_seconds`
- **Expected Output Schema:** JSON object containing `word_count`, `estimated_speaking_seconds`, `structure_analysis`, `clarity_analysis`, `length_analysis`, `strengths`, `improvements`, and `suggested_revision`.
- **Known Failure Modes:** Misidentifying Present-Past-Future transitions in informal speech.

### `star_eval`

- **File:** `prompts/star_eval.txt`
- **Version:** `1.0.0`
- **Purpose:** Evaluates behavioral interview responses using STAR components and speech metrics.
- **Required Inputs:** `question_type`, `question`, `answer`, `speech_metrics_str`
- **Expected Output Schema:** JSON object containing `star_score`, STAR component assessments, `verbal_metrics`, and `feedback`.
- **Known Failure Modes:** Missing evidence excerpts for very short answers.

### `summary`

- **File:** `prompts/summary.txt`
- **Version:** `1.1.0`
- **Purpose:** Produces a concise resume summary with strengths, weaknesses, and improvement suggestions.
- **Required Inputs:** `company_name`, `target_role`, `job_description`, `resume_text`
- **Expected Output Schema:** JSON object containing `strengths`, `weaknesses`, `grammar_suggestions`, `formatting_suggestions`, and `summary`.
- **Known Failure Modes:** Generic summaries when the job description is empty.

---

## Inline Code Prompts

Some prompt instructions are constructed directly in application code rather than stored as `.txt` templates.

### `CoordinatorAgent._build_coordinator_prompt`

- **File:** `agents/coordinator.py`
- **Version:** `Config.PROMPT_VERSION` (default `2026.12.1`)
- **Purpose:** Builds system and user prompt sections for coordinated placement analysis.
- **Inputs:** Resume text and selected options, including company name, target role, and job description.
- **Expected Output Schema:** Structured JSON dictionary conforming to the coordinator placement-analysis schema.
- **Known Failure Modes:** Invalid model response types and truncated inputs.

---

## Output Validation Guidelines

All structured AI outputs should be validated before being consumed by application logic.

Recommended checks:

1. Confirm that the response is valid JSON when JSON is required.
2. Check that required keys are present.
3. Validate value types.
4. Reject unexpected or malformed structures.
5. Handle missing optional fields safely.
6. Avoid trusting AI-generated numerical claims without supporting input.
7. Use the appropriate retry or fallback mechanism when validation fails.

The catalog describes expected output contracts. The implementation and corresponding schemas remain the authoritative source.

---

## Known Failure Modes

| Failure | Recommended Handling |
|---|---|
| Invalid JSON | Use the appropriate JSON repair or retry prompt |
| Missing required fields | Validate and retry or return a controlled error |
| Truncated response | Reduce input size or retry with bounded context |
| Hallucinated resume metrics | Require evidence from supplied candidate data |
| Empty candidate input | Return a helpful validation message |
| AI provider unavailable | Use the existing fallback or report service unavailability |
| Unexpected output type | Reject the response before downstream processing |
| Excessively long output | Apply output-length constraints and validation |

Do not silently convert invalid AI output into apparently successful results.

---

## Rules for Changing an Existing Prompt

1. **Bump the Version**

   Update the version declaration in the relevant prompt file.

2. **Preserve Required Inputs**

   Do not remove or rename placeholders without updating every caller and relevant test.

3. **Preserve Output Compatibility**

   If the output structure changes, update the corresponding parser, schema, UI consumer, and tests.

4. **Document the Change**

   Update this catalog with the new version, purpose, input fields, output structure, and known failure modes.

5. **Protect Candidate Data**

   Do not introduce instructions that encourage fabrication of skills, experience, qualifications, or achievements.

6. **Review Prompt Security**

   Keep candidate-provided resumes, job descriptions, and other external content clearly separated from trusted system instructions.

7. **Run Regression Tests**

   Execute the relevant prompt documentation, template, security, and evaluation tests before submitting a PR.

---

## Regression Testing

Run the catalog synchronization test:

```bash
python -m unittest tests.test_prompt_catalog_docs -v
```

Run the broader prompt-related test suite:

```bash
pytest tests/test_prompt_templates.py \
tests/test_prompt_evaluation.py \
tests/test_prompt_injection_defense.py \
tests/test_prompt_injection_hardening.py \
tests/test_prompt_injection_protection.py \
tests/test_resume_prompt_guard.py \
tests/test_ai_model_prompt_version.py -v
```

Also run the documentation tests where available:

```bash
python -m unittest tests.test_prompts_docs_1995 tests.test_prompt_catalog_docs -v
```

A prompt change should not be considered complete until the relevant tests pass or any known failures are clearly documented.

---

## Template for Documenting New Prompts

Copy this template whenever a new prompt template is added.

```markdown
### `<prompt_name>`

- **File:** `prompts/<prompt_name>.txt`
- **Version:** `1.0.0`
- **Purpose:** Describe the exact feature and behavior supported by this prompt.
- **Required Inputs:** List every required placeholder.
- **Optional Inputs:** List optional placeholders, if any.
- **Expected Output Schema:** Describe the exact JSON keys, types, and nested structures, or specify plain text.
- **Known Failure Modes:** Document likely malformed outputs, missing fields, and edge cases.
- **Fallback / Recovery:** Describe retries, validation, or fallback behavior.
- **Related Tests:** List tests covering this prompt.
```

### New Prompt Contribution Checklist

- [ ] Prompt file is added under `prompts/`.
- [ ] Version declaration is present.
- [ ] Required placeholders are documented.
- [ ] Calling code supplies all required inputs.
- [ ] Expected output structure is documented.
- [ ] Output validation is implemented where needed.
- [ ] Failure modes and recovery behavior are documented.
- [ ] Prompt catalog entry is added.
- [ ] Regression tests are added or updated.
- [ ] Relevant documentation tests pass.
- [ ] `CONTRIBUTING.md` continues to link to this catalog.

---

## Maintenance

This document must remain synchronized with the actual prompt templates and calling code.

When a prompt is added, removed, renamed, or modified, update this catalog in the same pull request.

For questions about prompt behavior, consult the actual template, its calling code, and its associated tests rather than relying on this document alone.
