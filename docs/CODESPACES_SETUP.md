# Opening in GitHub Codespaces & VS Code Dev Containers

Skip local Python and dependency setup by opening this repository in a pre-configured **Python 3.11** dev container (`.devcontainer/devcontainer.json`).

## What the Dev Container Configures

- **Runtime:** `mcr.microsoft.com/devcontainers/python:3.11`
- **Dependencies & Tests (`postCreateCommand`):** Installs `requirements.txt` and `pytest`, creates a local `.env` from `.env.example` if absent, and runs `pytest -q` automatically.
- **Port Forwarding:** Forwards port `5000` (`AI Campus Placement Agent`) so you can preview the running web app right from your browser.
- **Recommended Editor Extensions:** Python, Pylance, Ruff, Black Formatter, and Jinja HTML.

## Quick Start in GitHub Codespaces

1. On GitHub, click **Code** -> **Codespaces** -> **Create codespace on main**.
2. Wait for the `postCreateCommand` setup and test run to finish in the terminal.
3. Start the app:
   ```bash
   python app.py
   ```
4. Open the forwarded port `5000` notification (or the **Ports** tab) to view the app in your browser.

## Keeping Secrets Out of Configuration

Never place API keys, passwords, or `FLASK_SECRET_KEY` values inside `.devcontainer/devcontainer.json` or commit `.env`.

- **GitHub Codespaces Secrets:** Add `GEMINI_API_KEY` and `FLASK_SECRET_KEY` in **GitHub Settings -> Codespaces -> Secrets** for your fork or repository; Codespaces injects them as environment variables automatically.
- **Demo Mode Without Keys:** If you leave `GEMINI_API_KEY` unset, the app still runs and lets you explore the sample placement analysis without external AI calls.
