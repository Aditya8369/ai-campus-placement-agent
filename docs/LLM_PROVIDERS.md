# LLM Provider Setup (Hosted Gemini API vs. Local Ollama)

The AI Campus Placement Agent supports switching between a hosted cloud API (**Google Gemini**) and a local model server (**Ollama**) through environment variables — no code changes required.

## Selecting the Provider

Set `LLM_PROVIDER` in your `.env` file or container environment:

| `LLM_PROVIDER` | Behavior | Data Destination |
|---|---|---|
| `gemini` *(default)* | Uses the Google Gemini API (`GEMINI_API_KEY`) | External hosted API |
| `ollama` *(or `local`)* | Uses a local Ollama server (`OLLAMA_BASE_URL`) | Stays on your machine |

The active provider and its data destination are displayed in the UI under the upload privacy notice (`GET /api/ai-provider`).

## Option 1: Hosted Google Gemini API (Default)

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

## Option 2: Local Model Server with Ollama (No API Cost, Offline Data)

1. Install Ollama from [ollama.com](https://ollama.com/) and start the server:
   ```bash
   ollama serve
   ```
2. Pull a JSON-capable instruction model (for example `llama3.1` or `qwen2.5:7b`):
   ```bash
   ollama pull llama3.1
   ```
3. Configure `.env`:
   ```env
   LLM_PROVIDER=ollama
   OLLAMA_BASE_URL=http://localhost:11434
   OLLAMA_MODEL=llama3.1
   OLLAMA_TIMEOUT=60
   ```

## Output Validation & Retry Behavior

- Model outputs are parsed as JSON and validated against expected structural keys.
- If a smaller local model returns malformed JSON or omits required keys, the provider layer **automatically retries once** with an explicit JSON format correction prompt.
- If the retry also fails, a friendly error message is returned instead of a raw parser traceback.
