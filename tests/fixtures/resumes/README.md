# Synthetic Resume Test Fixtures

> **PRIVACY NOTICE:** All content in this directory is **100% fabricated and synthetic**. Candidate names, `@example.*` email addresses, `555`-exchange phone numbers, universities, employers, and projects are invented purely for automated parser and scoring tests. **Real resumes or real personal data (PII) must never be committed to this repository.**

## Included Synthetic Resumes

### Profile & Edge-Case Text Fixtures (`*.txt`)

| Filename | Profile | Tested Characteristics |
|---|---|---|
| `fresher_resume.txt` | Entry-level CS fresher | Standard graduation GPA, one internship, two projects, core stack |
| `experienced_resume.txt` | Experienced engineer (5+ yrs) | Multiple roles, graduate degree, leadership & system-scale metrics |
| `non_it_resume.txt` | Non-IT (Mechanical Engineering) | Core CAD/manufacturing tools, Six Sigma, non-software internship |
| `short_resume.txt` | Very short resume | Minimal sections and low word count without work experience |
| `long_resume.txt` | Long multi-role CV | Extensive skills categories, 3 roles, 4 projects, publications |
| `many_projects_resume.txt` | Project-heavy portfolio | Six distinct software/ML/systems projects with varied tech stacks |
| `missing_sections_resume.txt` | Missing core sections | Intentionally omits Skills, Experience, Projects, and Summary |
| `core_ece_resume.txt` | Core Electronics / Embedded | Firmware, RTOS, Verilog, and hardware-interfacing terminology |

### Layout Text Fixtures (`*.txt`) & Binary Corpus (`golden/`)

- `single_column_resume.txt`, `two_column_resume.txt`, `table_resume.txt`, `no_headings_resume.txt` — layout diversity fixtures consumed by `tests/test_resume_parser.py`.
- `encrypted_sample.pdf` — password-protected PDF fixture for encryption-guard tests.
- `golden/` — binary PDF/DOCX extraction corpus with [`golden/README.md`](golden/README.md).

## Using Fixtures in Tests

Load fixtures through the shared helper module [`tests/resume_fixtures.py`](../../resume_fixtures.py):

```python
from tests.resume_fixtures import load_resume_fixture, list_resume_fixtures

text = load_resume_fixture("fresher_resume.txt")
all_fixtures = list_resume_fixtures()
```

## How to Add More Fixtures

1. Create a `.txt` file under `tests/fixtures/resumes/<style>_resume.txt`.
2. **Use strictly fabricated details only:**
   - Use clearly synthetic names (for example `Candidate <Label>` or invented non-real placeholder names).
   - Use RFC 2606 example email domains only (`@example.com`, `@example.org`, `@example.net`, `@example.invalid`, or `@test.*`).
   - Use fictitious `555`-exchange phone numbers only (for example `(555) 123-4567` or `+1-555-880-0808`).
   - Use invented university and company names.
3. Register the filename and profile tag in `SYNTHETIC_RESUME_FIXTURES` inside [`tests/resume_fixtures.py`](../../resume_fixtures.py).
4. Run the privacy & parser verification suites before opening a pull request:
   ```bash
   python3 -m unittest -v tests.test_resume_fixtures_1991 tests.test_resume_section_completeness
   pytest tests/test_resume_parser.py tests/test_resume_section_validation.py -v
   ```
