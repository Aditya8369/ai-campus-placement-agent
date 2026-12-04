"""
Tests for pdoc API Documentation & Docstring Coverage Enforcement (#1147)
========================================================================
Verifies:
1. `[tool.interrogate]` threshold and `dev` dependencies in `pyproject.toml`.
2. CI workflow builds HTML docs with `pdoc`, uploads artifacts, and runs `interrogate`.
3. `CONTRIBUTING.md` documents the Google docstring style and ratchet threshold policy.
4. Package docstring coverage meets threshold and drops below threshold fail cleanly.
"""

from pathlib import Path

from scripts.check_docs import (
    DEFAULT_PACKAGES,
    PROJECT_ROOT,
    load_interrogate_config,
    main as check_docs_main,
    measure_docstring_coverage,
)


def test_pyproject_defines_interrogate_threshold_and_doc_tools():
    pyproject_text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "pdoc" in pyproject_text
    assert "interrogate" in pyproject_text

    cfg = load_interrogate_config(PROJECT_ROOT / "pyproject.toml")
    assert float(cfg.get("fail-under", 0.0)) >= 85.0
    assert cfg.get("ignore-init-method") is True
    assert cfg.get("ignore-init-module") is True


def test_ci_workflow_runs_interrogate_and_publishes_pdoc_artifact():
    ci_text = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "api-docs-and-docstrings:" in ci_text
    assert "interrogate agents blueprints db routes utils" in ci_text
    assert "pdoc --docformat google -o docs/api agents blueprints db routes utils" in ci_text
    assert "api-module-docs" in ci_text
    assert "upload-artifact@v4" in ci_text


def test_contributing_documents_docstring_style_and_ratchet_policy():
    contrib_text = (PROJECT_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "Docstring Style & API Documentation" in contrib_text
    assert "Google-style" in contrib_text
    assert "Args:" in contrib_text
    assert "Returns:" in contrib_text
    assert "Raises:" in contrib_text
    assert "pdoc" in contrib_text
    assert "interrogate" in contrib_text
    assert "only increase" in contrib_text


def test_main_packages_pass_docstring_coverage_and_low_coverage_fails(tmp_path):
    pkg_dirs = [PROJECT_ROOT / pkg for pkg in DEFAULT_PACKAGES]
    cfg = load_interrogate_config(PROJECT_ROOT / "pyproject.toml")
    threshold = float(cfg["fail-under"])

    report = measure_docstring_coverage(pkg_dirs)
    assert report["percentage"] >= threshold
    assert check_docs_main([]) == 0

    # Verify coverage below threshold exits with non-zero status code
    undocumented_pkg = tmp_path / "sample_pkg"
    undocumented_pkg.mkdir()
    (undocumented_pkg / "helpers.py").write_text(
        "def helper_one(x):\n    return x + 1\n\ndef helper_two(y):\n    return y * 2\n",
        encoding="utf-8",
    )
    rc_fail = check_docs_main([str(undocumented_pkg), "--fail-under", "85.0"])
    assert rc_fail == 1
