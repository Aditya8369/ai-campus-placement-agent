# Analyzer Development Guide

Contributors can add new resume or placement analyzers independently without modifying `CoordinatorAgent` or core route handlers. Every analyzer implements a shared contract (`BaseAnalyzer`), is discovered automatically by `AnalyzerRegistry`, and runs inside `AnalyzerPipeline` with per-section failure isolation.

## 1. Shared Analyzer Interface (`analyzers/base.py`)

Subclass `BaseAnalyzer` and define:

- **`name`** (`str`): Unique section key under which the analyzer's output is stored (e.g. `"resume_analysis"`).
- **`required_inputs`** (`Tuple[str, ...]`): Keys that must exist in the execution `context` dictionary before `run()` is called.
- **`result_schema`** (`Dict[str, Any]`): Declarative output schema validated by the pipeline (`type`, optional `required_keys`, optional `nullable`).
- **`run(self, context: Dict[str, Any]) -> Any`**: Executes the analyzer and returns the structured result.
- **`default_fallback(self) -> Any`** *(optional)*: Fallback value returned if `run()` raises an exception or fails validation.

## 2. Discovery & Registration (`analyzers/registry.py`)

`AnalyzerRegistry.discover("analyzers")` automatically imports submodules inside `analyzers/` and registers every concrete `BaseAnalyzer` subclass whose `auto_register` is `True` and `name` is non-empty. You can also register explicitly with `@register_analyzer` or `registry.register(MyAnalyzer)`.

## 3. Failure Isolation (`analyzers/pipeline.py`)

`AnalyzerPipeline(registry).run(context, selected=[...])` runs only the selected analyzers (or all registered analyzers if `selected` is omitted):

- If an analyzer raises an exception, is missing a `required_inputs` key, or violates its `result_schema`:
  - Only **that analyzer's** section receives `section_status[name] = "unavailable"` and `section_errors[name] = "<error message>"` (plus `"status": "unavailable"` and `"error"` on dict fallbacks).
  - All other analyzers continue executing normally and the overall report still succeeds.

## 4. Example: Adding a New Analyzer

Create a module such as `analyzers/word_count.py`:

```python
from typing import Any, Dict, Tuple

from analyzers.base import BaseAnalyzer
from analyzers.registry import register_analyzer


@register_analyzer
class WordCountAnalyzer(BaseAnalyzer):
    name = "word_count"
    required_inputs: Tuple[str, ...] = ("resume_text",)
    result_schema: Dict[str, Any] = {
        "type": dict,
        "required_keys": ("word_count", "character_count"),
    }

    def default_fallback(self) -> Dict[str, Any]:
        return {"word_count": 0, "character_count": 0}

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        text = context["resume_text"] or ""
        words = [token for token in text.split() if token]
        return {
            "word_count": len(words),
            "character_count": len(text),
        }
```

### Running the Example in the Pipeline

```python
from analyzers.pipeline import AnalyzerPipeline
from analyzers.registry import AnalyzerRegistry

registry = AnalyzerRegistry()
registry.discover("analyzers")

pipeline = AnalyzerPipeline(registry)
result = pipeline.run(
    {"resume_text": "Python developer with Flask and SQL experience"},
    selected=["word_count"],
)
print(result.sections["word_count"])
# {'word_count': 7, 'character_count': 46}
```
