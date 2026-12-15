# Open-Source Contributor & Testing Playbook

Welcome to the **AI Campus Placement Agent** repository! This guide documents how to set up your local development environment, build **100% self-contained, new-file-only feature modules**, write isolated `pytest` unit tests using `tmp_path` and `monkeypatch`, and submit clean pull requests.

---

## 1. Local Virtual Environment & Setup

### Prerequisites
- **Python:** 3.11+ (`python --version`)
- **Git:** 2.35+
- **Browser:** Modern Chromium/Firefox/Edge for testing Bootstrap 5 interactive templates

### Step-by-Step Installation

#### Linux / macOS / WSL
```bash
git clone [https://github.com/](https://github.com/)<your-fork>/ai-campus-placement-agent.git
cd ai-campus-placement-agent

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
pip install pytest flake8 black
