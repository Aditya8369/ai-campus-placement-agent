"""`pip install -r requirements.txt` must be enough to import the app (#942).

`agents/outreach_agent.py` imports `docx` at module level without a guard, so the
distribution has to stay declared. `tests/conftest.py` already imports the app, but it
fails as an opaque collection error; these checks name the missing package directly.
"""

import importlib.util
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def declared_packages():
    names = set()
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names.add(re.split(r"[<>=!;\[]", line)[0].strip().lower())
    return names


def test_python_docx_is_declared():
    assert "python-docx" in declared_packages(), (
        "agents/outreach_agent.py imports `docx` at module level, so python-docx must "
        "stay in requirements.txt or the documented install cannot start the app"
    )


def test_docx_module_is_importable():
    assert importlib.util.find_spec("docx") is not None, (
        "python-docx is not installed here; `pip install -r requirements.txt` should provide it"
    )
