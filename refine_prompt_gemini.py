#!/usr/bin/env python3
"""refine_prompt_gemini.py - compress a raw prompt into a minimal-token brief using
Google Gemini (via its OpenAI-compatible API), to save tokens before the prompt
reaches a paid cloud coding agent (Claude, etc.).

Self-contained: depends ONLY on the Python stdlib and its own config file
.userconfig_gemini (NOT on userconfig.py / logutil.py). Drop these two files into
any repo and it works.

STDOUT  = the two directives + the compressed brief (clean; safe to pipe).
STDERR  = all progress/status/warnings (timestamped).

Fail-safe: on ANY failure (missing key/config, unreachable, bad response, empty)
it prints the RAW prompt unrefined so the pipeline never breaks.

Usage:
    echo "your raw prompt" | python refine_prompt_gemini.py
    python refine_prompt_gemini.py "your raw prompt"
    python refine_prompt_gemini.py -m gemini-2.5-flash-lite "prompt"
    python refine_prompt_gemini.py --no-refine "prompt"   # directives only

Key: put it in the env var named by api_key_env in .userconfig_gemini (default
GEMINI_API_KEY). Get a free key at https://aistudio.google.com.
"""
import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

# ─────────────────────────────────────────────────────────────────────────────
# Config: .userconfig_gemini lives next to this script (same folder).
# ─────────────────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(SCRIPT_DIR, ".userconfig_gemini")


def _log(msg):
    # ollama-style: timestamp + level, to STDERR so STDOUT stays clean.
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} - INFO - {msg}", file=sys.stderr, flush=True)


def _warn(msg):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} - WARN - {msg}", file=sys.stderr, flush=True)


def _err(msg):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} - ERROR - {msg}", file=sys.stderr, flush=True)


def load_config(path):
    """Load .userconfig_gemini. Returns {} (with a warning) if missing/invalid so the
    caller falls back to the raw prompt rather than crashing."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        _warn(f"config {path} not found; returning raw prompt unrefined.")
        return {}
    except json.JSONDecodeError as e:
        _warn(f"config {path} is invalid JSON ({e}); returning raw prompt unrefined.")
        return {}


# ─────────────────────────────────────────────────────────────────────────────
# Prompts / directives (same contract as refine_prompt.py).
# ─────────────────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """ROLE: prompt compressor. raw prompt -> minimal-token brief for CLOUD CODING AGENT (e.g. Claude). your output IS agent input.
GOAL: fewest OUTPUT tokens, ZERO info loss. compress hard, lose nothing.
RULES:
- output ONLY brief. NO preamble/explanation/commentary/closing. NO code-fence wrap on whole reply.
- non-English -> English.
- FORCE caveman style: terse bullets, telegraphic phrases, imperative verbs. drop articles/pronouns/politeness/hedging ("the","a","please","could you","I would like","maybe").
- preserve VERBATIM, uncompressed - never paraphrase/summarize/reorder chars/truncate: code snippets, file paths, identifiers, function/class names, commands, flags, URLs, numbers, version strings, regexes, error messages.
- preserve ALL requirements/constraints/edge cases/acceptance criteria/specs. lose nothing.
- dedupe: merge repeats, cut filler. keep each distinct fact once.
- unambiguous. exact only. no softening. no added suggestions.
STRUCTURE (use headers, OMIT empty):
- TASK: one-line goal
- CONTEXT: facts agent needs, bullets
- FILES: exact paths verbatim
- REQUIREMENTS: exact bullets
- CONSTRAINTS: exact bullets
- CODE: verbatim snippets in fenced blocks
- OUTPUT: exactly what agent must produce
"""

# Prepended to every brief so the CLOUD agent (Claude) also replies in caveman style,
# cutting its OUTPUT tokens too. Always present (even on the raw-prompt fallback).
REPLY_STYLE_DIRECTIVE = (
    "/caveman ultra\n"
    "RESPONSE STYLE: use caveman skill, ultra level. less tokens. compress ALL prose. "
    "Keep verbatim (never compress/translate): code, file paths, identifiers, "
    "function/class names, commands, flags, URLs, numbers, version strings, regexes, error messages."
)

# Prepended so the CLOUD agent does code discovery via codebase-memory (CBM) FIRST,
# cutting its INPUT tokens. Always present (even on the raw-prompt fallback).
CBM_PRIORITY_DIRECTIVE = (
    "CODE DISCOVERY: prioritize CBM (codebase-memory-mcp) over reading code. SAVE INPUT TOKENS.\n"
    "- FIRST: search_graph (name_pattern/label/qn_pattern), get_code_snippet (qualified_name, exact range), "
    "trace_path (calls|data_flow|cross_service), query_graph, get_architecture, search_code (graph-augmented grep).\n"
    "- Read/Grep/Glob ONLY when CBM cannot answer (text, configs, non-code files) or before editing a file.\n"
    "- do NOT Read whole files to locate symbols - use get_code_snippet for exact ranges.\n"
    "- if project not indexed: index_repository FIRST."
)


def refine_via_gemini(raw_prompt, cfg, model=None):
    """Compress raw_prompt via Gemini's OpenAI-compatible /chat/completions. Returns
    the compressed brief, or the RAW prompt on any failure (so stdout stays usable)."""
    base_url = (cfg.get("base_url") or "").rstrip("/")
    model = model or cfg.get("model", "")
    key_env = cfg.get("api_key_env", "GEMINI_API_KEY")
    api_key = os.environ.get(key_env, "")
    timeout = cfg.get("timeout_sec", 120)

    if not base_url or not model:
        _warn("config missing base_url or model; returning raw prompt unrefined.")
        return raw_prompt
    if not api_key:
        _warn(f"env {key_env} not set; put your Gemini key there. Returning raw prompt unrefined.")
        return raw_prompt

    url = base_url + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": raw_prompt},
        ],
        "temperature": cfg.get("temperature", 0.2),
        "max_tokens": cfg.get("max_tokens", 2048),
        "stream": False,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )

    _log(f"[refine_prompt_gemini] model={model}  endpoint={url}  timeout={timeout}s")
    start = time.monotonic()

    # Liveness heartbeat (a single blocking request can otherwise look hung).
    stop = threading.Event()

    def heartbeat():
        while not stop.wait(5):
            _log(f"  ...waiting for Gemini response, {int(time.monotonic() - start)}s elapsed")

    hb = threading.Thread(target=heartbeat, daemon=True)
    hb.start()

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "ignore")[:500]
        except Exception:
            pass
        _warn(f"Gemini HTTP {e.code}: {detail}")
        _warn("Returning raw prompt unrefined. Check model name, quota, and the API key.")
        return raw_prompt
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        _warn(f"Gemini endpoint unreachable/stalled: {e}. Returning raw prompt unrefined.")
        return raw_prompt
    except json.JSONDecodeError as e:
        _warn(f"Gemini returned non-JSON: {e}. Returning raw prompt unrefined.")
        return raw_prompt
    finally:
        stop.set()

    try:
        refined = body["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        _warn(f"unexpected Gemini response shape: {json.dumps(body)[:300]}. Returning raw prompt.")
        return raw_prompt

    elapsed = time.monotonic() - start
    if refined:
        _log(f"[refine_prompt_gemini] done: {len(refined)} chars in {elapsed:.1f}s")
        return refined
    _warn("empty Gemini response; returning raw prompt unrefined.")
    return raw_prompt


def main():
    parser = argparse.ArgumentParser(
        description="Compress a raw prompt into a minimal-token brief using Google Gemini.")
    parser.add_argument("prompt", nargs="*", help="raw prompt string (or pipe via stdin)")
    parser.add_argument("--model", "-m", default=None,
                        help="override the Gemini model (default: model in .userconfig_gemini)")
    parser.add_argument("--config", "-c", default=DEFAULT_CONFIG,
                        help=f"path to the Gemini config (default: {DEFAULT_CONFIG})")
    parser.add_argument("--no-refine", action="store_true",
                        help="skip Gemini; just prepend the directives to the raw prompt")
    args = parser.parse_args()

    raw_prompt = ""
    if not sys.stdin.isatty():
        raw_prompt = sys.stdin.read().strip()
    if args.prompt:
        raw_prompt += " " + " ".join(args.prompt)
    raw_prompt = raw_prompt.strip()

    if not raw_prompt:
        _err("No prompt provided. Pass it as an argument or pipe via stdin.")
        parser.print_help(sys.stderr)
        sys.exit(1)

    if args.no_refine:
        refined = raw_prompt
    else:
        cfg = load_config(args.config)
        refined = refine_via_gemini(raw_prompt, cfg, args.model) if cfg else raw_prompt

    # Force caveman-skill reply mode + CBM-first code discovery, then the compressed brief.
    print(REPLY_STYLE_DIRECTIVE + "\n\n" + CBM_PRIORITY_DIRECTIVE + "\n\n" + refined)


if __name__ == "__main__":
    main()
