"""userconfig.py - load .userconfig for Python scripts.

Usage:
    from userconfig import CONFIG, STACK, ROOT, subst
    model = CONFIG["ollama"]["llm_model"]
    exts  = STACK["code_extensions"]
    cmd   = subst(STACK["verify"][0]["args"])   # fills {subdir},{engine_path}
"""
import json
import os
import re
import shutil
import subprocess
import sys
import glob as _glob

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from logutil import info, warn, error, build_step

# Standalone tool root. Config discovery checks here first, then walks upward so
# a host project can provide its own .userconfig when this repo is a submodule.
ROOT = os.path.dirname(os.path.abspath(__file__))

# Minimal defaults so refine_prompt / gate can start without a local .userconfig
# (portable distribution, or first run before copying the example).
_DEFAULT_CONFIG = {
    "ollama": {
        "host": "http://127.0.0.1:11434",
        "generate_url": "http://localhost:11434/api/generate",
        "llm_model": "qwen3-coder:30b",
        "embed_model": "nomic-embed-text:latest",
        "temperature": 0.2,
        "timeout_sec": 120,
    },
    "cloud_services": [],
    "developer": {"slug": "dev"},
}


def _walk_up_for(name, start_dir, max_levels=6):
    """Return (path, containing_dir) for the first ancestor that has `name`, or (None, None)."""
    cur = os.path.abspath(start_dir)
    for _ in range(max_levels + 1):
        candidate = os.path.join(cur, name)
        if os.path.isfile(candidate):
            return candidate, cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return None, None


def _resolve_config_path():
    """Find a config file without hard-crashing when ROOT has no .userconfig.

    Order:
      1. ROOT/.userconfig
      2. Walk parents for .userconfig (for example, a host project containing this submodule)
      3. ROOT/.userconfig.example
      4. Walk parents for .userconfig.example
      5. None → caller uses in-code defaults
    """
    path = os.path.join(ROOT, ".userconfig")
    if os.path.isfile(path):
        return path, "userconfig"

    found, _ = _walk_up_for(".userconfig", ROOT)
    if found:
        return found, "userconfig-parent"

    path = os.path.join(ROOT, ".userconfig.example")
    if os.path.isfile(path):
        return path, "example"

    found, _ = _walk_up_for(".userconfig.example", ROOT)
    if found:
        return found, "example-parent"

    return None, "defaults"


def load():
    path, source = _resolve_config_path()
    if path is None:
        warn(
            "No .userconfig or .userconfig.example found (searched from %s upward); "
            "using built-in ollama defaults. Copy .userconfig.example to .userconfig "
            "or run from a full HexaFleetGodot checkout.",
            ROOT,
        )
        cfg = json.loads(json.dumps(_DEFAULT_CONFIG))  # deep copy
    else:
        if source != "userconfig":
            warn("Loading %s from %s (no .userconfig under %s).", source, path, ROOT)
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        # Ensure ollama keys exist even if a minimal example was loaded.
        ollama = cfg.setdefault("ollama", {})
        for k, v in _DEFAULT_CONFIG["ollama"].items():
            ollama.setdefault(k, v)
        cfg.setdefault("cloud_services", [])
    active = cfg.get("active_stack")
    cfg["stack"] = cfg.get("stacks", {}).get(active, {})
    return cfg


CONFIG = load()
STACK = CONFIG.get("stack", {})


def _sanitize_slug(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())[:16]


def author_slug():
    """Short identity tag for this developer, used in session ids and learnings so
    parallel devs never collide. Priority: developer.slug in .userconfig ->
    git user.email local-part -> git user.name -> machine name -> 'dev'."""
    slug = _sanitize_slug(CONFIG.get("developer", {}).get("slug", ""))
    if slug:
        return slug
    for key in ("user.email", "user.name"):
        try:
            r = subprocess.run(["git", "config", key], cwd=ROOT,
                               capture_output=True, text=True)
        except Exception:
            continue
        if r.returncode == 0:
            val = r.stdout.strip()
            if "@" in val:
                val = val.split("@", 1)[0]
            slug = _sanitize_slug(val)
            if slug:
                return slug
    return _sanitize_slug(os.environ.get("COMPUTERNAME", "")) or "dev"


def shared_log_path():
    """Absolute path to the committed, merge-union JSONL of shared learnings."""
    rel = CONFIG.get("mem0", {}).get("shared_log", ".agent/memory/learnings.jsonl")
    return os.path.join(ROOT, *rel.split("/"))


def mem0_db_dir():
    """Absolute path to the local (gitignored) mem0 vector cache."""
    rel = CONFIG.get("mem0", {}).get("db_dir", ".agent/mem0_db")
    return os.path.join(ROOT, *rel.split("/"))


def resolve_engine():
    """Resolve the engine command for the active stack.

    Order: first engine_cli_candidate found on PATH -> engine_path (if it exists)
    -> engine_path as-is -> first candidate -> "". This lets verify steps use a
    PATH-installed engine and fall back to an absolute engine_path.
    """
    for cand in STACK.get("engine_cli_candidates", []):
        if shutil.which(cand):
            return cand
    engine_path = STACK.get("engine_path", "")
    if engine_path and os.path.exists(engine_path):
        return engine_path
    if engine_path:
        return engine_path
    candidates = STACK.get("engine_cli_candidates", [])
    return candidates[0] if candidates else ""


def engine_root():
    """Installation dir of the engine, derived from engine_path.

    For Unity, engine_path points at ...\\<version>\\Editor\\Unity.exe; build_dll.bat
    wants the ...\\<version> root (it re-appends \\Editor\\Unity.exe itself). For any
    other engine we fall back to the directory containing the executable.
    """
    ep = STACK.get("engine_path", "")
    if not ep:
        return ""
    if os.path.basename(ep).lower() == "unity.exe":
        return os.path.dirname(os.path.dirname(ep))
    return os.path.dirname(ep) or ep


def subst(value):
    """Replace {subdir}, {engine_path}, {engine}, {root} and {engine_root} tokens."""
    tokens = {
        "{subdir}": CONFIG.get("project", {}).get("subdir", "."),
        "{engine_path}": STACK.get("engine_path", ""),
        "{engine}": resolve_engine(),
        "{root}": ROOT,
        "{engine_root}": engine_root(),
    }
    def one(s):
        for k, v in tokens.items():
            s = s.replace(k, v)
        return s
    if isinstance(value, list):
        return [one(s) for s in value]
    return one(value)


def run_verify():
    """Run the active stack's verify steps. Returns (ok, output).

    ok is True if every step passed or was skipped; output is the combined
    stdout+stderr of the steps that ran (so callers can locate which source file
    broke the build). A step's existence check uses 'engine_check' (e.g. the
    Unity.exe path) when set, so skip_if_engine_missing skips when the ENGINE is
    absent rather than when the command — which for Unity is the always-present
    build_dll.bat — is absent. .bat/.cmd commands run through 'cmd /c' since
    CreateProcess can't launch them directly on Windows.
    """
    combined = ""
    for step in STACK.get("verify", []):
        cmd = subst(step["cmd"])
        check = subst(step["engine_check"]) if step.get("engine_check") else cmd
        check_exists = bool(shutil.which(check)) or os.path.exists(check)
        if not check_exists:
            if step.get("skip_if_engine_missing"):
                warn(f"Engine '{check}' not found; skipping verify step '{step.get('name')}'.")
                continue
            error(f"Required engine '{check}' for '{step.get('name')}' not found.")
            return (False, combined)

        args = subst(step.get("args", []))
        run_cmd = (["cmd", "/c", cmd] + args) if cmd.lower().endswith((".bat", ".cmd")) else ([cmd] + args)
        with build_step(f"verify step '{step.get('name')}'"):
            result = subprocess.run(run_cmd, capture_output=True, text=True)
        out = (result.stdout or "") + (result.stderr or "")
        combined += out
        if step.get("fail_on_nonzero") and result.returncode != 0:
            error("verify step '%s' failed (exit %s). Output:\n%s", step.get("name"), result.returncode, out)
            return (False, combined)
        for pat in step.get("fail_on_match", []):
            if pat in out:
                error("verify step '%s' matched failure pattern '%s'. Output:\n%s", step.get("name"), pat, out)
                return (False, combined)
    return (True, combined)


# ─────────────────────────────────────────────
# IDE agent chat log (source for Ollama-generated summary / lessons / commit msg)
# ─────────────────────────────────────────────
def _newest(pattern):
    if not pattern:
        return None
    files = [f for f in _glob.glob(pattern) if os.path.isfile(f)]
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def resolve_agent_log():
    """Return (path, source_cfg) for the active IDE agent chat log.

    active='auto' -> the source whose newest file is most recently modified
    (i.e. the IDE you are actually using). NOT antigravity by default.
    Returns (None, {}) if nothing matches.
    """
    al = CONFIG.get("agent_logs", {})
    sources = al.get("sources", {})
    active = al.get("active", "auto")

    if active != "auto" and active in sources:
        src = sources[active]
        return (_newest(src.get("glob", "")), src)

    best = None  # (path, src)
    for src in sources.values():
        p = _newest(src.get("glob", ""))
        if p and (best is None or os.path.getmtime(p) > os.path.getmtime(best[0])):
            best = (p, src)
    return best if best else (None, {})


def _flatten_content(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for b in content:
            if isinstance(b, dict):
                if b.get("type") == "text" and b.get("text"):
                    parts.append(b["text"])
            elif isinstance(b, str):
                parts.append(b)
        return "\n".join(parts)
    return ""


def _parse_log_line(data, fmt, src):
    """Return (ROLE, text) for one jsonl line, or (None, None) to skip."""
    if fmt == "antigravity":
        source = data.get("source", "")
        mtype = data.get("type", "")
        content = data.get("content", "")
        if source in src.get("user_sources", ["USER_EXPLICIT"]) or mtype in src.get("user_types", ["USER_INPUT"]):
            return ("USER", content)
        if source == src.get("agent_source", "MODEL") and mtype == src.get("agent_type", "PLANNER_RESPONSE"):
            return ("AGENT", content)
        return (None, None)

    if fmt == "claude":
        # Claude Code / Cursor jsonl: {"type":"user"|"assistant","message":{"content":...}}
        t = data.get("type", "")
        msg = data.get("message", {}) or {}
        content = msg.get("content", data.get("content", ""))
        text = _flatten_content(content)
        if not text or not text.strip():
            return (None, None)
        if t == "user":
            return ("USER", text)
        if t == "assistant":
            return ("AGENT", text)
        return (None, None)

    return (None, None)


def read_chat_log(path=None, src=None, max_chars=None):
    """Read an IDE agent chat log into plain 'USER/AGENT' markdown text.

    If path is None, resolves the active log via resolve_agent_log().
    Truncates to the most recent max_chars (config agent_logs.max_chars).
    """
    if path is None:
        path, src = resolve_agent_log()
    if not path or not os.path.exists(path):
        return ""
    src = src or {}
    fmt = src.get("format", "antigravity")

    out = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            role, text = _parse_log_line(data, fmt, src)
            if role and text:
                out.append(f"**{role}**:\n{text}\n")

    txt = "\n".join(out)
    mc = max_chars if max_chars is not None else CONFIG.get("agent_logs", {}).get("max_chars")
    if mc and len(txt) > mc:
        txt = txt[-mc:]
    return txt
