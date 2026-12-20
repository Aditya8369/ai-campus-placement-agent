PYTHON ?= python3
VENV_DIR ?= .venv
VENV_PYTHON_POSIX = $(VENV_DIR)/bin/python
VENV_PYTHON_WIN = $(VENV_DIR)/Scripts/python.exe
ACTIVE_PYTHON = $(if $(wildcard $(VENV_PYTHON_POSIX)),$(VENV_PYTHON_POSIX),$(if $(wildcard $(VENV_PYTHON_WIN)),$(VENV_PYTHON_WIN),$(PYTHON)))

.DEFAULT_GOAL := help
.PHONY: help setup run test test-js lint clean

help:
	@echo "AI Campus Placement Agent - Contributor Commands"
	@echo "  make setup   Prepare virtual environment, install pinned dependencies, and initialize .env"
	@echo "  make run     Start the local Flask development server"
	@echo "  make test    Run the pytest suite using CI environment defaults"
	@echo "  make test-js Run client-side JavaScript unit tests via Vitest (npm test)"
	@echo "  make lint    Run CI flake8 and black formatting checks"
	@echo "  make clean   Remove caches, temporary files, and test coverage artifacts"

setup:
	@test -d "$(VENV_DIR)" || $(PYTHON) -m venv "$(VENV_DIR)"
	@PY_BIN="$(VENV_DIR)/bin/python"; \
	if [ -x "$(VENV_DIR)/Scripts/python.exe" ]; then PY_BIN="$(VENV_DIR)/Scripts/python.exe"; fi; \
	"$$PY_BIN" -m pip install --upgrade pip && \
	"$$PY_BIN" -m pip install --require-hashes --no-deps -r requirements-lock.txt && \
	"$$PY_BIN" -m pip install -r requirements.txt && \
	"$$PY_BIN" -m pip install pytest pytest-cov hypothesis flake8 black
	@test -f .env || cp .env.example .env
	@echo "Setup complete. Activate with: source $(VENV_DIR)/bin/activate (or run make test / make run)"

run:
	@$(ACTIVE_PYTHON) app.py

test:
	@FLASK_SECRET_KEY=$${FLASK_SECRET_KEY:-ci-test-secret-key} RATE_LIMIT_ENABLED=false $(ACTIVE_PYTHON) -m pytest -v

test-js:
	@npm test

lint:
	@$(ACTIVE_PYTHON) -m flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
	@$(ACTIVE_PYTHON) -m flake8 . --count --exit-zero --max-complexity=15 --max-line-length=127 --statistics
	@$(ACTIVE_PYTHON) -m black --check .

clean:
	@$(ACTIVE_PYTHON) scripts/clean_local_artifacts.py --apply
	@$(ACTIVE_PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in map(pathlib.Path, ('build', 'dist', 'test-results'))]; [p.unlink(missing_ok=True) for p in map(pathlib.Path, ('.coverage', 'coverage.xml'))]"
