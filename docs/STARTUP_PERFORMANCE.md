# Startup Performance & Lazy Library Loading

Heavy document and PDF libraries (`PyPDF2`, `python-docx`, `reportlab`) are deferred until the first request that actually parses or exports a PDF/DOCX file, rather than being imported eagerly at application startup.

## How It Works

1. **`utils/lazy_loader.py`**: Provides `@lru_cache(maxsize=None)`-backed `lazy_import(module_path, attr_name)` so heavy modules and classes are imported once on first use and reused across all subsequent calls.
2. **Deferred Document Modules**:
   - `utils/pdf_reader.py`, `utils/format_checker.py`, `utils/pdf_page_issue_detector.py`: defer `PyPDF2.PdfReader` and `PyPDF2.errors.PdfReadError`.
   - `utils/pdf_accessibility.py`: defers `reportlab.platypus.SimpleDocTemplate` and caches `AccessibleDocTemplate` via `get_accessible_doc_template_class()` / PEP 562 `__getattr__`.
   - `utils/resume_builder.py`, `utils/resume_exporter.py`, `utils/resume_generator.py`, `utils/report_generator.py`: defer `docx` and `reportlab` imports via PEP 562 `__getattr__`, caching resolved objects in module globals on first access.

## Benchmark Results

Measured with `python scripts/benchmark_startup.py --runs 5`:

- **Before lazy loading:** Eager top-level imports loaded `PyPDF2`, `docx`, and `reportlab` on startup (and failed immediately in environments without optional document dependencies installed).
- **After lazy loading:**
  - Runs (5 fresh processes): `[787.09, 490.37, 441.92, 401.25, 370.61] ms`
  - **Median import time:** `441.92 ms`
  - **Eager heavy libraries in `sys.modules` at startup:** `none`

Run the benchmark locally anytime:
```bash
python scripts/benchmark_startup.py --runs 5
```
