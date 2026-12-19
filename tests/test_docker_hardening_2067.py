"""Container hardening, image minimization, and healthcheck verification tests (#2067)."""

import fnmatch
import pathlib
import re
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCKERFILE = REPO_ROOT / "Dockerfile"
DOCKERIGNORE = REPO_ROOT / ".dockerignore"
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"
COMPOSE_POSTGRES_FILE = REPO_ROOT / "docker-compose.postgres.yml"


def _split_dockerfile_stages(content: str):
    """Split Dockerfile text into (stage_name, stage_body) tuples."""
    stages = []
    current_name = None
    current_lines = []
    for line in content.splitlines():
        m = re.match(r"^\s*FROM\s+[^\s]+(?:\s+AS\s+([^\s]+))?", line, re.IGNORECASE)
        if m:
            if current_name is not None:
                stages.append((current_name, "\n".join(current_lines)))
            current_name = m.group(1) or f"stage_{len(stages)}"
            current_lines = [line]
        elif current_name is not None:
            current_lines.append(line)
    if current_name is not None:
        stages.append((current_name, "\n".join(current_lines)))
    return stages


def _dockerignore_rules(content: str):
    return [
        line.strip()
        for line in content.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def _is_ignored(rel_path: str, rules) -> bool:
    """Evaluate .dockerignore style rules (supports basic negation overrides)."""
    norm = rel_path.strip("/")
    ignored = False
    for raw_rule in rules:
        negated = raw_rule.startswith("!")
        pattern = raw_rule[1:] if negated else raw_rule
        pattern_clean = pattern.rstrip("/")
        matches = (
            norm == pattern_clean
            or norm.startswith(pattern_clean + "/")
            or fnmatch.fnmatch(norm, pattern)
            or fnmatch.fnmatch(pathlib.PurePosixPath(norm).name, pattern)
            or fnmatch.fnmatch(norm, pattern_clean + "/*")
        )
        if matches:
            ignored = not negated
    return ignored


class TestDockerfileHardening2067(unittest.TestCase):
    """Verify multi-stage build, non-root runtime, production WSGI, and HEALTHCHECK."""

    def setUp(self):
        self.content = DOCKERFILE.read_text(encoding="utf-8")
        self.stages = _split_dockerfile_stages(self.content)

    def test_multi_stage_build_separates_builder_and_runtime(self):
        self.assertGreaterEqual(len(self.stages), 2, "Dockerfile must use a multi-stage build")
        builder_name, builder_body = self.stages[0]
        runtime_name, runtime_body = self.stages[-1]

        self.assertEqual(builder_name, "builder")
        self.assertEqual(runtime_name, "runtime")
        self.assertIn("FROM python:3.11-slim", builder_body)
        self.assertIn("FROM python:3.11-slim", runtime_body)

        # Build tools belong in builder stage only
        self.assertIn("gcc", builder_body)
        self.assertNotIn("apt-get", runtime_body)
        self.assertNotIn("gcc", runtime_body)
        self.assertIn("COPY --from=builder /install /usr/local", runtime_body)

    def test_runtime_stage_excludes_dev_packages(self):
        _, builder_body = self.stages[0]
        for dev_pkg in ("pytest", "hypothesis", "flake8", "black"):
            self.assertIn(dev_pkg, builder_body)
        self.assertIn("requirements-runtime.txt", builder_body)

    def test_app_runs_as_non_root_user(self):
        _, runtime_body = self.stages[-1]
        self.assertRegex(runtime_body, r"groupadd\s+.*appgroup")
        self.assertRegex(runtime_body, r"useradd\s+.*appuser")
        self.assertIn("COPY --chown=appuser:appgroup . .", runtime_body)
        self.assertIn("chown -R appuser:appgroup", runtime_body)

        user_directives = re.findall(r"(?m)^\s*USER\s+(\S+)\s*$", runtime_body)
        self.assertTrue(user_directives, "Runtime stage must declare USER")
        self.assertEqual(user_directives[-1], "appuser")
        self.assertNotIn("root", user_directives)

        # USER must come before HEALTHCHECK and CMD
        user_pos = runtime_body.rfind("USER appuser")
        hc_pos = runtime_body.find("HEALTHCHECK")
        cmd_pos = runtime_body.rfind("CMD ")
        self.assertGreater(hc_pos, user_pos)
        self.assertGreater(cmd_pos, user_pos)

    def test_healthcheck_calls_lightweight_endpoint(self):
        _, runtime_body = self.stages[-1]
        self.assertIn("HEALTHCHECK", runtime_body)
        self.assertIn("/healthz", runtime_body)
        self.assertIn("urllib.request.urlopen", runtime_body)

    def test_production_wsgi_entrypoint_and_env(self):
        _, runtime_body = self.stages[-1]
        self.assertIn("APP_ENV=production", runtime_body)
        self.assertIn("FLASK_DEBUG=0", runtime_body)
        self.assertIn('CMD ["gunicorn"', runtime_body)
        self.assertIn("wsgi:app", runtime_body)
        self.assertNotIn("flask --app", runtime_body)
        self.assertNotIn("python app.py", runtime_body)


class TestDockerignoreExclusions2067(unittest.TestCase):
    """Ensure .dockerignore excludes secrets, uploads, databases, git history, and bloat."""

    def setUp(self):
        self.rules = _dockerignore_rules(DOCKERIGNORE.read_text(encoding="utf-8"))

    def test_excludes_env_uploads_databases_and_git_history(self):
        must_exclude = [
            ".env",
            ".env.local",
            ".env.production",
            "server.key",
            "cert.pem",
            "uploads/resume_123.pdf",
            "uploads/nested/doc.docx",
            "reports/report_123.pdf",
            "placement_agent.db",
            "placement_agent.db-wal",
            "placement_agent.db-shm",
            "database.db",
            "app.sqlite",
            "app.sqlite3",
            "instance/app.db",
            "backups/backup_2026.db",
            ".git",
            ".git/HEAD",
            ".git/objects/aa/bb",
            ".github/workflows/ci.yml",
            "tests/test_docker_setup.py",
            "node_modules/pkg/index.js",
            "htmlcov/index.html",
        ]
        for path in must_exclude:
            with self.subTest(excluded_path=path):
                self.assertTrue(_is_ignored(path, self.rules), f"{path} must be excluded by .dockerignore")

    def test_keeps_runtime_source_and_templates(self):
        must_include = [
            "app.py",
            "wsgi.py",
            "gunicorn.conf.py",
            "config.py",
            "requirements.txt",
            "routes/api.py",
            "utils/safe_return_url.py",
            "templates/index.html",
            "static/css/style.css",
            ".env.example",
        ]
        for path in must_include:
            with self.subTest(included_path=path):
                self.assertFalse(_is_ignored(path, self.rules), f"{path} must NOT be excluded by .dockerignore")


class TestComposeHealthchecks2067(unittest.TestCase):
    """Verify compose manifests also probe lightweight health endpoints in production."""

    def test_compose_files_define_healthchecks(self):
        compose = COMPOSE_FILE.read_text(encoding="utf-8")
        self.assertIn("healthcheck:", compose)
        self.assertIn("/health", compose)
        self.assertIn("APP_ENV=production", compose)
        self.assertIn("FLASK_DEBUG=0", compose)

        pg_compose = COMPOSE_POSTGRES_FILE.read_text(encoding="utf-8")
        self.assertIn("healthcheck:", pg_compose)
        self.assertIn("/healthz", pg_compose)


if __name__ == "__main__":
    unittest.main()
