# Adding Problems to the Browser OA Coding Sandbox

The in-browser Online Assessment (OA) coding sandbox (`/coding-practice/oa-sandbox`) currently supports **JavaScript** executed exclusively inside a browser Web Worker (never on the server).

## Adding a New Problem (Data File Only)

Open [`data/oa_coding_problems.json`](../data/oa_coding_problems.json) and append a new object to `"problems"`:

```json
{
  "id": "unique-kebab-id",
  "title": "Problem Title",
  "difficulty": "Easy",
  "recommended_minutes": 15,
  "time_limit_ms": 1500,
  "function_name": "solve",
  "description": "Clear problem statement.",
  "starter_code": "function solve(arg1) {\n  return arg1;\n}",
  "visible_tests": [
    { "args": ["sample"], "expected": "sample" }
  ],
  "hidden_tests": [
    { "args": ["edge"], "expected": "edge" }
  ]
}
```

No Python, route, or JavaScript changes are required—the page reads `data/oa_coding_problems.json` directly.
