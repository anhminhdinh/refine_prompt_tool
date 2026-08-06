# refine_prompt_gemini.py — Gemini-only prompt compressor

A **self-contained** script that compresses a raw prompt into a minimal-token brief
using **Google Gemini** (via its OpenAI-compatible API), then prepends two directives
so your paid cloud coding agent (Claude, etc.) also replies tersely and discovers code
via CBM first. Goal: spend fewer tokens, lose nothing.

Unlike `refine_prompt.py`, this script depends **only on the Python stdlib + its own
config** — no `userconfig.py`, `logutil.py`, or Ollama. Two files are all you need:

- `refine_prompt_gemini.py` — the script
- `.userconfig_gemini` — its config (same folder as the script)

---

## 1. Get a free Gemini API key

Go to **https://aistudio.google.com → "Get API key"**. Free tier, no billing required.

## 2. Put the key in an env var (never in the config file)

`.userconfig_gemini` is **tracked in git**, so the key must live in an env var, not the
file. The config's `api_key_env` holds the env var *name* (default `GEMINI_API_KEY`).

PowerShell — persist for your user (new terminals pick it up):

```powershell
setx GEMINI_API_KEY "AIza...your-key..."
```

PowerShell — current session only:

```powershell
$env:GEMINI_API_KEY = "AIza...your-key..."
```

Bash (Git Bash) — current session:

```bash
export GEMINI_API_KEY="AIza...your-key..."
```

## 3. Config — `.userconfig_gemini`

```jsonc
{
  "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", // prefix before /chat/completions
  "model": "gemini-3.5-flash",     // see "Choosing a model" below
  "api_key_env": "GEMINI_API_KEY", // env var NAME holding the key (not the key)
  "temperature": 0.2,              // low = compress, don't rewrite
  "max_tokens": 2048,
  "timeout_sec": 120
}
```

## 4. Run it

```bash
# pipe via stdin
echo "your raw prompt here" | python refine_prompt_gemini.py

# or as an argument
python refine_prompt_gemini.py "your raw prompt here"

# override the model for one run
python refine_prompt_gemini.py -m gemini-2.5-flash-lite "your raw prompt"

# directives only, skip Gemini (no API call)
python refine_prompt_gemini.py --no-refine "your raw prompt"

# use a different config file
python refine_prompt_gemini.py -c /path/to/other.json "your raw prompt"
```

**stdout** = the two directives + the compressed brief (clean, safe to pipe into your
agent). **stderr** = timestamped progress/warnings.

---

## Choosing a model

Tested on 2026-06-18 against the Gemini OpenAI-compat endpoint:

| Model                   | Status | Notes |
|-------------------------|--------|-------|
| `gemini-2.5-flash-lite` | ✅ works | **configured default** — fastest (~1.3s), cheap, clean text — best for frequent compression |
| `gemini-3.5-flash`      | ✅ works | heavyweight: ~48s and frequent transient `503 high demand` right now |
| `gemini-2.5-flash`      | ⚠️ works | "thinking" model — can burn the token budget on reasoning |
| `gemini-2.0-flash`      | ❌ `429 limit:0` | free tier disabled for this model on the current key |

If `gemini-3.5-flash` feels slow or keeps returning 503, switch the `model` in
`.userconfig_gemini` (or pass `-m gemini-2.5-flash-lite`) — that's the sweet spot for
prompt compression.

---

## Fail-safe behavior

The script **never breaks your pipeline**. On any failure it logs the reason to stderr
and prints the **raw prompt unrefined** (still with the two directives prepended):

- Missing/invalid `.userconfig_gemini` → raw prompt.
- `api_key_env` not set in the environment → raw prompt.
- `HTTP 401/403` → bad/missing key.
- `HTTP 404` → model name doesn't exist for this key.
- `HTTP 429 (RESOURCE_EXHAUSTED)` → quota/rate limit; `limit: 0` means the free tier is
  disabled for that model — switch models.
- `HTTP 503 (UNAVAILABLE)` → transient overload; just retry.

The HTTP error body from Google is printed on stderr so you can see exactly which case
you hit.

---

## How it differs from `refine_prompt.py`

| | `refine_prompt.py` | `refine_prompt_gemini.py` |
|---|---|---|
| Backends | Ollama (local) + optional cloud | Gemini only |
| Config | `.userconfig` (shared, many sections) | `.userconfig_gemini` (just this script) |
| Deps | `userconfig.py`, `logutil.py` | Python stdlib only |
| Use when | you have Ollama or a shared toolchain | you just want Gemini, portable & standalone |
