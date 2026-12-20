# Startup Performance & Lazy Library Loading

Heavy libraries (`google-genai`, `PyPDF2` / `pypdf`, `python-docx`, `reportlab`, `requests` / `urllib3`, and `beautifulsoup4`) are deferred until the feature that needs them is first invoked, rather than being imported eagerly at application startup.

## Startup Import Budget

- **Documented Startup Import Budget:** **`250.0 ms`** median fresh-process cold import across all 18 core document, PDF, DOCX, AI, HTTP/HTML, and agent startup modules (`DEFAULT_STARTUP_IMPORT_BUDGET_MS = 250.0` in `scripts/benchmark_startup.py`).
- **Eager Heavy-Library Gate:** Zero heavy third-party packages (`google`, `google.genai`, `PyPDF2`, `pypdf`, `docx`, `reportlab`, `bs4`, `requests`, `urllib3`) may appear in `sys.modules` on startup import.
- **Automated Enforcement:** `tests/test_lazy_startup_imports.py` runs `scripts/benchmark_startup.py` in a fresh Python process and fails if any heavy library is imported eagerly or if startup import latency exceeds the `250.0 ms` budget.

## How It Works

1. **`utils/lazy_loader.py`**: Provides `@lru_cache(maxsize=None)`-backed `lazy_import(module_path, attr_name)` so heavy modules and classes are imported once on first use and reused across all subsequent calls.
2. **Deferred Document & PDF Modules**:
   - `utils/pdf_reader.py`: defers `PyPDF2` (`PdfReader`, `PdfReadError`, encryption error types) and `docx` inside extraction helpers while keeping patchable targets for tests.
   - `utils/pdf_metadata_service.py`: defers `pypdf` / `PyPDF2` inside `read_pdf_metadata` and `strip_pdf_metadata`.
   - `utils/pdf_link_inspector.py`: defers `PyPDF2.PdfReader` inside `extract_pdf_annotations_and_text`.
   - `utils/format_checker.py`, `utils/pdf_page_issue_detector.py`: defer `PyPDF2.PdfReader` and `docx`.
   - `utils/pdf_accessibility.py`: defers `reportlab.platypus.SimpleDocTemplate` and caches `AccessibleDocTemplate` via `get_accessible_doc_template_class()`.
   - `utils/resume_builder.py`, `utils/resume_exporter.py`, `utils/resume_generator.py`, `utils/report_generator.py`: defer `docx` and `reportlab` imports via PEP 562 `__getattr__`, caching resolved objects in module globals on first access.
   - `agents/outreach_agent.py`: defers `docx`, `docx.shared`, and `docx.enum.text` inside `_load_docx_tools()` called by `export_to_docx` and `export_cover_letter_docx`.
3. **Deferred AI SDK & HTTP/HTML Parsing Modules**:
   - `utils/llm/gemini_provider.py`, `utils/llm/errors.py`, `utils/llm_provider.py`: defer `google.genai` and `google.genai.types` until client creation or model invocation.
   - `utils/job_url_extractor.py`: defers `requests`, `urllib3` transport classes (via PEP 562 `__getattr__`), and `bs4.BeautifulSoup` until URL fetch or HTML extraction.
   - `agents/github_agent.py`, `utils/resume_link_service.py`: defer `requests` inside network-calling methods.
   - `utils/accessibility_audit.py`, `utils/lighthouse_ci.py`: defer `bs4.BeautifulSoup` inside HTML audit entry points.

## Benchmark Results

### Historical Baseline (Initial Document Lazy-Loading Rollout)
Measured earlier with `python scripts/benchmark_startup.py --runs 5`:
- Runs (5 fresh processes): `[787.09, 490.37, 441.92, 401.25, 370.61] ms`
- **Median import time:** `441.92 ms`

### Lazy Imports & Budget Gate (#2319)
Measured in fresh subprocesses against installed system packages (`requests`, `beautifulsoup4`) and runtimes without optional document packages (`PyPDF2`, `docx`):

- **Before (#2319):**
  - `utils.pdf_reader`, `agents.outreach_agent`, `agents.coordinator` failed immediately on import (`ModuleNotFoundError: No module named 'PyPDF2'` / `'docx'`) because top-level imports ran even when no document was parsed.
  - Eager `requests` / `bs4` / `urllib3` single-module cold imports: `utils.job_url_extractor` (`175.88 ms`), `utils.lighthouse_ci` (`98.89 ms`), `utils.accessibility_audit` (`91.67 ms`), `utils.resume_link_service` (`81.91 ms`), `agents.github_agent` (`75.15 ms`).
  - Combined 15 importable startup modules median: **`139.72 ms`** with eager `['bs4', 'requests']` in `sys.modules`.
- **After (#2319):**
  - Individual single-module cold imports: `utils.job_url_extractor` (`28.61 ms`), `utils.lighthouse_ci` (`29.34 ms`), `utils.accessibility_audit` (`17.62 ms`), `utils.resume_link_service` (`27.19 ms`), `agents.github_agent` (`26.30 ms`), `utils.pdf_reader` (`39.45 ms`), `agents.outreach_agent` (`61.88 ms`), `agents.coordinator` (`70.20 ms`).
  - Combined same 15-module set median: **`61.22 ms`** (**56% faster**) with zero eager heavy libraries.
  - Full 18-module startup benchmark (`python scripts/benchmark_startup.py --runs 5 --budget-ms 250`): runs `[74.27, 74.1, 76.75, 72.85, 75.54] ms`, median **`74.27 ms`** (Budget: `<= 250.00 ms`, `PASS`), **Eager heavy libraries in `sys.modules` at startup:** `none`.

Run the benchmark locally anytime:
```bash
python scripts/benchmark_startup.py --runs 5 --budget-ms 250
```
