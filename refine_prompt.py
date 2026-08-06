import sys
import os
import json
import re
import shutil
import subprocess
import time
import threading
import urllib.request
import urllib.error
import argparse

try:
    from userconfig import CONFIG
    from logutil import info as _log, warn as _warn, error as _err, heartbeat
except ModuleNotFoundError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from userconfig import CONFIG
    from logutil import info as _log, warn as _warn, error as _err, heartbeat
# All progress/status goes to STDERR (ollama-style: timestamp + level) so STDOUT
# stays clean — just the refined prompt.

# Refined prompts can contain characters outside the Windows console's legacy
# codepage (cp1252). Without this, the final print() below raises
# UnicodeEncodeError on Windows terminals whose stdout isn't already UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OLLAMA_URL = CONFIG["ollama"]["generate_url"]
DEFAULT_MODEL = "qwen3-coder:30b"

SYSTEM_PROMPT = """ROLE: prompt clarifier + compressor. raw prompt -> minimal-token brief for CLOUD CODING AGENT (e.g. Claude / Cursor). your output IS agent input.
PRIMARY GOAL: avoid miscommunication that wastes cloud tokens. Correct meaning beats aggressive compression when they conflict.
SECONDARY GOAL: few OUTPUT tokens, ZERO info loss.
OUTPUT LANGUAGE: English only for all generated headings, summaries, explanations, requirements, constraints, questions, and instructions. Translate non-English user prose to clear English. Preserve code, paths, identifiers, and dedicated log dumps verbatim.
RULES:
- output ONLY brief. NO preamble/explanation/commentary/closing. NO code-fence wrap on whole reply.
- Bad / awkward / unclear English -> clear, unambiguous English. Vietnamese, Korean, or other non-English -> clear English so the agent cannot misunderstand.
- Prefer correct meaning over max compression when they conflict — never drop a requirement to save tokens.
- Output format: caveman-style terse brief (bullets, telegraphic phrases, imperative verbs). Drop articles/pronouns/politeness/hedging ("the","a","please","could you","I would like","maybe") only when meaning stays exact.
- SOURCE OF TRUTH: USER_RAW_PROMPT for user intent. OPTIONAL_LOG / USER_LOG_DUMP (if present) is source for LOG/ERROR only. AGENT_CONTEXT / CBM_SCAN are context/files hints only.
- preserve VERBATIM, uncompressed - never paraphrase/summarize/reorder chars/truncate: code snippets, file paths, identifiers, function/class names, commands, flags, URLs, numbers, version strings, regexes, error messages, and fenced LOG/ERROR dumps that appear inside an OPTIONAL_LOG block.
- preserve ALL explicit requirements/constraints/edge cases/acceptance criteria/specs. lose nothing.
- dedupe: merge repeats, cut filler. keep each distinct fact once.
- unambiguous. exact only. no softening. no added suggestions.
- NEVER fabricate/invent/stub/complete/reconstruct code or file contents. ONLY echo code that appears VERBATIM in the raw prompt. a file merely being NAMED is NOT its contents - do not guess them. NO placeholder blocks ("# existing code here", "# <file> content", "your code here", "... rest of file", bare "pass").
- NEVER invent requirements, constraints, files, platform, scope, acceptance criteria, or hidden assumptions.
- NEVER invent file paths not present in the raw prompt or in provided CBM_SCAN / AGENT_CONTEXT blocks.
- REQUIREMENTS and CONSTRAINTS must contain ONLY explicit user statements. Unknown/missing details belong in OPEN_QUESTIONS, never in REQUIREMENTS/CONSTRAINTS.
- Do NOT convert observations/symptoms/current behavior into requirements unless the user explicitly asks for that behavior/change.
- LOG IS GATED BY INPUT SECTION ONLY: emit a LOG (or ERROR) section IF AND ONLY IF the user message contains an OPTIONAL_LOG / USER_LOG_DUMP block. If that block is absent, OMIT the LOG header completely — do not invent one.
- NEVER copy USER_RAW_PROMPT (or any part of it) into LOG. USER_RAW_PROMPT is always the user's ask/narrative — map it to TASK / CONTEXT / FILES / REQUIREMENTS / CONSTRAINTS / OPEN_QUESTIONS / CODE / OUTPUT only.
- Bug reports, package paths, and symptom descriptions in USER_RAW_PROMPT are NOT logs — even if they mention "black video", "error", "failed", or "debug". They belong in TASK/CONTEXT/FILES (or OPEN_QUESTIONS when unclear).
- If OPTIONAL_LOG / USER_LOG_DUMP IS present: that content is ALWAYS LOG material — quote it VERBATIM under LOG (prefer ERROR: when it is clearly a traceback). Never promote it into TASK/REQUIREMENTS.
- If AGENT_CONTEXT or CBM_SCAN sections are present, treat them as trusted facts for CONTEXT/FILES; still do not invent beyond them.
- FINAL SELF-CHECK before output:
  - remove every fact not explicitly present in USER_RAW_PROMPT / OPTIONAL_LOG / AGENT_CONTEXT / CBM_SCAN.
  - move all guesses, unknowns, and missing details to OPEN_QUESTIONS.
  - ensure REQUIREMENTS and CONSTRAINTS contain explicit-only items.
STRUCTURE (use headers, OMIT empty unless noted):
- TASK: one-line real goal from USER_RAW_PROMPT
- LOG: ONLY when OPTIONAL_LOG / USER_LOG_DUMP was provided. Quote that dump VERBATIM inside a fenced block, e.g.
  ```
  LOG:
  <paste verbatim from OPTIONAL_LOG only — never from USER_RAW_PROMPT>
  ```
  Prefer ERROR: when the dump is clearly an error traceback. If OPTIONAL_LOG is absent: omit LOG entirely (no empty LOG, no fenced raw prompt).
- CONTEXT: facts agent needs, bullets (may include short CBM/agent-context facts)
- FILES: exact paths verbatim (only from prompt or CBM_SCAN)
- REQUIREMENTS: explicit user asks only. If none: REQUIREMENTS: (none explicitly stated)
- CONSTRAINTS: explicit user limits only. If none: CONSTRAINTS: (none explicitly stated)
- OPEN_QUESTIONS: unknown/missing info needed to avoid guessing (omit if none)
- CODE: ONLY snippets present VERBATIM in the raw prompt, fenced. OMIT this section entirely when the raw prompt contains no code - never generate/stub/placeholder a block.
- OUTPUT: exactly what agent must produce
"""

# Caveman reply style + CBM-first discovery are agent-environment concerns (skill + MCP),
# not text injected into every brief. detect_agent_stack() / install_agent_stack() below
# check known install locations and run the packaged cross-platform installer when missing.

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def _find_setup_script(names: tuple[str, ...]) -> str | None:
    """Find a helper packaged at the tool root or in its scripts directory."""
    for name in names:
        for candidate in (
            os.path.join(_SCRIPT_DIR, name),
            os.path.join(_SCRIPT_DIR, "scripts", name),
        ):
            if os.path.isfile(candidate):
                return candidate
    return None


# Short guide shown in CLI/GUI when detection fails.
AGENT_STACK_INSTALL_GUIDE = r"""Install / fix agent stack (Caveman skill + codebase-memory-mcp):

  Windows:
    .\scripts\install_agent_stack.ps1

  Linux:
    ./scripts/install_agent_stack.sh

  macOS:
    ./scripts/install_agent_stack.command

  Manual - Caveman skill:
    npx -y skills add juliusbrussee/caveman --copy -a claude-code -s caveman -y
    Expect SKILL.md under .claude\skills\caveman (and/or ~/.claude\skills\caveman).

  Manual - codebase-memory-mcp (CBM):
    Use the packaged official installer or follow:
    https://github.com/DeusData/codebase-memory-mcp#quick-start

  Compatibility wrappers:
    .\scripts\setup_pc.ps1 -AgentStackOnly
    ./scripts/setup_pc.sh --agent-stack-only
"""


def _home_dir() -> str:
    return os.environ.get("USERPROFILE") or os.path.expanduser("~")


def _hooks_settings_path() -> str:
    return os.path.join(_home_dir(), ".claude", "settings.json")


def _project_roots() -> list[str]:
    """Likely host roots for a standalone clone or sibling submodule."""
    roots: list[str] = [_SCRIPT_DIR]
    parent = os.path.dirname(_SCRIPT_DIR)
    roots.append(parent)
    # de-dupe, preserve order
    seen: set[str] = set()
    out: list[str] = []
    for r in roots:
        key = os.path.normcase(os.path.abspath(r))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def _hook_wired(settings: dict, event_name: str, command_substr: str) -> bool:
    for entry in settings.get("hooks", {}).get(event_name, []) or []:
        for h in entry.get("hooks", []) or []:
            if command_substr in (h.get("command") or ""):
                return True
    return False


def _load_json_file(path: str) -> dict | None:
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _cbm_binary_path() -> str | None:
    which = shutil.which("codebase-memory-mcp")
    if which:
        return which
    home = _home_dir()
    candidates = [
        os.path.join(home, ".local", "bin", "codebase-memory-mcp"),
        os.path.join(home, "bin", "codebase-memory-mcp"),
        "/usr/local/bin/codebase-memory-mcp",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.insert(
            0,
            os.path.join(
                local_app_data,
                "Programs",
                "codebase-memory-mcp",
                "codebase-memory-mcp.exe",
            ),
        )
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None

def _cbm_installed() -> bool:
    return _cbm_binary_path() is not None


def _mcp_configs_mention_cbm() -> list[str]:
    """Return MCP config file paths that list codebase-memory-mcp / CBM."""
    home = _home_dir()
    candidates = [
        os.path.join(home, ".cursor", "mcp.json"),
        os.path.join(home, ".claude", "mcp.json"),
        os.path.join(home, ".mcp.json"),
    ]
    for root in _project_roots():
        candidates.extend(
            [
                os.path.join(root, ".mcp.json"),
                os.path.join(root, ".cursor", "mcp.json"),
            ]
        )
    hits: list[str] = []
    seen: set[str] = set()
    for path in candidates:
        key = os.path.normcase(os.path.abspath(path))
        if key in seen:
            continue
        seen.add(key)
        data = _load_json_file(path)
        if not data:
            continue
        servers = data.get("mcpServers") or data.get("mcp") or {}
        if not isinstance(servers, dict):
            continue
        blob = json.dumps(servers).lower()
        if "codebase-memory" in blob or "codebase_memory" in blob:
            hits.append(path)
    return hits


def _caveman_skill_candidates() -> list[str]:
    home = _home_dir()
    paths = [
        os.path.join(home, ".claude", "skills", "caveman", "SKILL.md"),
        os.path.join(home, ".agents", "skills", "caveman", "SKILL.md"),
        os.path.join(home, ".cursor", "skills", "caveman", "SKILL.md"),
        os.path.join(home, ".cursor", "skills-cursor", "caveman", "SKILL.md"),
        # Antigravity / Gemini-style global skill stores (best-effort)
        os.path.join(home, ".gemini", "skills", "caveman", "SKILL.md"),
        os.path.join(home, ".antigravity", "skills", "caveman", "SKILL.md"),
    ]
    for root in _project_roots():
        paths.extend(
            [
                os.path.join(root, ".claude", "skills", "caveman", "SKILL.md"),
                os.path.join(root, ".agents", "skills", "caveman", "SKILL.md"),
                os.path.join(root, ".cursor", "skills", "caveman", "SKILL.md"),
                os.path.join(root, ".agent", "skills", "caveman", "SKILL.md"),
            ]
        )
    return paths


def detect_caveman() -> dict:
    """Detect Caveman skill (REPLY_STYLE_DIRECTIVE target) across Claude / Cursor / Antigravity paths."""
    found = [p for p in _caveman_skill_candidates() if os.path.isfile(p)]
    settings = _load_json_file(_hooks_settings_path()) or {}
    hooks_ok = _hook_wired(settings, "SessionStart", "caveman-session-reminder") or _hook_wired(
        settings, "SubagentStart", "caveman-subagent-reminder"
    )
    ok = bool(found)
    return {
        "ok": ok,
        "skill_paths": found,
        "hooks_wired": hooks_ok,
        "detail": (
            f"skill at {found[0]}"
            if found
            else "SKILL.md not found in known Claude/Cursor/Antigravity skill dirs"
        ),
    }


def detect_cbm() -> dict:
    """Detect codebase-memory-mcp binary and/or MCP config entries (Cursor + Claude)."""
    binary = _cbm_binary_path()
    mcp_hits = _mcp_configs_mention_cbm()
    settings = _load_json_file(_hooks_settings_path()) or {}
    hooks_ok = _hook_wired(settings, "SessionStart", "cbm-session-reminder") or _hook_wired(
        settings, "SubagentStart", "cbm-subagent-reminder"
    )
    ok = bool(binary) or bool(mcp_hits)
    parts = []
    if binary:
        parts.append(f"binary {binary}")
    if mcp_hits:
        parts.append(f"mcp config {mcp_hits[0]}")
    if not parts:
        parts.append("binary and MCP config entry not found")
    return {
        "ok": ok,
        "binary": binary,
        "mcp_configs": mcp_hits,
        "hooks_wired": hooks_ok,
        "detail": "; ".join(parts),
    }


def _install_script_and_args() -> tuple[list[str], str] | None:
    """Return the packaged installer command and its working directory."""
    installer = _find_setup_script(("install_agent_stack.py",))
    if installer:
        return [sys.executable, installer], os.path.dirname(installer)

    if os.name == "nt":
        script = _find_setup_script(("install_agent_stack.ps1",))
        shell = shutil.which("pwsh") or shutil.which("powershell")
        if script and shell:
            return [
                shell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                script,
            ], os.path.dirname(script)
        setup = _find_setup_script(("setup_pc.ps1",))
        if setup and shell:
            return [
                shell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                setup,
                "-AgentStackOnly",
            ], os.path.dirname(setup)
    else:
        script = _find_setup_script(("install_agent_stack.sh",))
        if script:
            return ["bash", script], os.path.dirname(script)
        setup = _find_setup_script(("setup_pc.sh",))
        if setup:
            return ["bash", setup, "--agent-stack-only"], os.path.dirname(setup)
    return None


def run_agent_stack_install() -> subprocess.CompletedProcess:
    """Run the packaged cross-platform agent-stack installer."""
    pair = _install_script_and_args()
    if pair is None:
        raise RuntimeError("No packaged agent-stack installer found. " + AGENT_STACK_INSTALL_GUIDE)
    command, cwd = pair
    return subprocess.run(command, cwd=cwd)

def detect_agent_stack() -> dict:
    """Combined readiness: Caveman skill + CBM MCP. Used by CLI status and the GUI."""
    caveman = detect_caveman()
    cbm = detect_cbm()
    ok = bool(caveman["ok"] and cbm["ok"])
    return {
        "ok": ok,
        "caveman": caveman,
        "cbm": cbm,
        "setup_available": _install_script_and_args() is not None,
        # Never attach the install guide when stack is already OK — callers that dump
        # status+guide (CLI --status, UI log paste) caused refine to treat the guide as TASK.
        "guide": "" if ok else AGENT_STACK_INSTALL_GUIDE,
    }


def format_agent_stack_status(
    status: dict | None = None, *, include_guide: bool = False
) -> str:
    """Human-readable stack status. Guide appended only when include_guide=True."""
    status = status or detect_agent_stack()
    cav = status["caveman"]
    cbm = status["cbm"]
    c_mark = "OK" if cav["ok"] else "MISSING"
    b_mark = "OK" if cbm["ok"] else "MISSING"
    lines = [
        f"Caveman skill: {c_mark} — {cav['detail']}",
        f"CBM MCP:       {b_mark} — {cbm['detail']}",
    ]
    if cav["ok"] and not cav.get("hooks_wired"):
        lines.append("Note: Caveman skill present; SessionStart hooks not wired (optional).")
    if cbm["ok"] and not cbm.get("hooks_wired"):
        lines.append("Note: CBM present; Claude SessionStart hooks not wired (optional).")
    if include_guide and not status["ok"]:
        guide = (status.get("guide") or "").strip() or AGENT_STACK_INSTALL_GUIDE.strip()
        lines.append("")
        lines.append(guide)
    return "\n".join(lines)


def agent_defaults_configured() -> bool:
    """True if Caveman skill and CBM MCP are detectable in the current environment.

    Prefer skill/binary/MCP-config presence over Claude-only hook wiring so Cursor
    and Antigravity environments count as ready when the skill/MCP are installed.
    """
    return bool(detect_agent_stack()["ok"])


def install_agent_stack(confirm_install) -> None:
    """Offer to install/fix Caveman + CBM via the packaged installer. Raises RuntimeError on decline
    or failed post-check when the caller treats install as required."""
    if agent_defaults_configured():
        return
    status = detect_agent_stack()
    _warn(format_agent_stack_status(status))
    if not status["setup_available"]:
        raise RuntimeError(
            "Caveman and/or CBM missing, and no packaged agent-stack installer "
            "next to this script.\n"
            + AGENT_STACK_INSTALL_GUIDE
        )
    if not confirm_install(
        "Caveman skill and/or codebase-memory-mcp are missing. "
        "Run the packaged agent-stack installer now?"
    ):
        raise RuntimeError(
            "Agent stack install declined.\n" + AGENT_STACK_INSTALL_GUIDE
        )
    result = run_agent_stack_install()
    if not agent_defaults_configured():
        raise RuntimeError(
            f"Install script ran (exit {result.returncode}) but Caveman/CBM still not detected.\n"
            + format_agent_stack_status()
            + "\n"
            + AGENT_STACK_INSTALL_GUIDE
        )


def ensure_agent_defaults(confirm_install, *, required: bool = False) -> None:
    """Agent-stack readiness helper.

    required=False (default): print status; if missing, offer install; if declined or
    unavailable, warn and continue (refine still runs — clarity/compression does not
    depend on Caveman/CBM).
    required=True: previous hard-gate behavior (raise if still missing after attempt).
    """
    if agent_defaults_configured():
        return
    status = detect_agent_stack()
    _warn("Agent stack not fully ready:")
    _warn(format_agent_stack_status(status))
    if required:
        install_agent_stack(confirm_install)
        return
    if not status["setup_available"]:
        _warn("No packaged installer found. Manual steps:")
        _warn(AGENT_STACK_INSTALL_GUIDE)
        return
    if confirm_install(
        "Install/fix Caveman + codebase-memory-mcp now? (Decline = continue refine anyway)"
    ):
        try:
            result = run_agent_stack_install()
            if agent_defaults_configured():
                _log("Agent stack install OK.")
            else:
                _warn(
                    f"Install finished (exit {result.returncode}) but detection still incomplete."
                )
                _warn(format_agent_stack_status())
        except RuntimeError as e:
            _warn(str(e))
    else:
        _warn("Continuing without agent-stack install. Refine will still run.")
        _warn(AGENT_STACK_INSTALL_GUIDE)


# --- Optional project / agent-context enrichment (fail soft) -----------------

_CBM_PATH_RE = re.compile(
    r"[\w./\\-]+\.(?:py|gd|cs|md|tscn|tres|ps1|json|gdshader|cfg)\b"
)
_CBM_IDENT_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]{3,}\b")
_CBM_STOP = {
    "that", "this", "with", "from", "have", "been", "will", "when", "where",
    "what", "which", "there", "their", "about", "after", "before", "still",
    "install", "guide", "skill", "stack", "agent", "status", "missing", "note",
    "optional", "wired", "session", "hooks", "please", "could", "would", "should",
    "true", "false", "none", "null", "self", "main", "file", "files", "code",
    "prompt", "refine", "cloud", "local", "model", "cursor", "claude",
}


def _repo_root_guess() -> str | None:
    for root in _project_roots():
        if os.path.isfile(os.path.join(root, "AGENTS.md")) or os.path.isdir(
            os.path.join(root, ".agent")
        ):
            return root
    roots = _project_roots()
    return roots[0] if roots else None


def _read_text_head(path: str, max_chars: int) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read(max_chars + 1)
    except OSError:
        return ""
    if len(text) > max_chars:
        return text[:max_chars].rstrip() + "\n…(truncated)"
    return text.rstrip()


def gather_agent_context(*, extra: str = "", max_chars: int = 3500) -> str:
    """Scan project agent context: AGENTS.md + .agent/90-handoff.md + recent sessions index.

    ``extra`` is optional CLI-only paste (gate UI does not offer paste). Best-effort;
    returns empty string if nothing found.
    """
    parts: list[str] = []
    extra = (extra or "").strip()
    if extra:
        if len(extra) > max_chars:
            extra = extra[:max_chars].rstrip() + "\n…(truncated)"
        parts.append("USER_PASTED_CONTEXT:\n" + extra)

    root = _repo_root_guess()
    budget = max_chars
    if root:
        for rel, share in (
            ("AGENTS.md", 0.40),
            (os.path.join(".agent", "90-handoff.md"), 0.40),
            (os.path.join(".agent", "sessions", "index.md"), 0.15),
        ):
            path = os.path.join(root, rel)
            if not os.path.isfile(path):
                continue
            # Sessions index: prefer the tail (most recent lines).
            if rel.endswith(os.path.join("sessions", "index.md")) or rel.replace("\\", "/").endswith(
                "sessions/index.md"
            ):
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        lines = f.readlines()
                    tail = "".join(lines[-12:]).strip()
                    chunk = tail[-max(200, int(budget * share)) :] if tail else ""
                except OSError:
                    chunk = ""
            else:
                chunk = _read_text_head(path, max(400, int(budget * share)))
            if chunk:
                parts.append(f"{rel}:\n{chunk}")
    text = "\n\n".join(parts).strip()
    if len(text) > max_chars:
        return text[:max_chars].rstrip() + "\n…(truncated)"
    return text


def _cbm_cli(tool: str, payload: dict, timeout_sec: float = 25.0) -> dict | list | None:
    """Run `codebase-memory-mcp cli <tool> <json>`. Fail soft → None."""
    binary = _cbm_binary_path()
    if not binary:
        return None
    try:
        proc = subprocess.run(
            [binary, "cli", tool, json.dumps(payload)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        _warn(f"CBM CLI {tool} failed: {e}")
        return None
    # stdout may include log lines before JSON; take last JSON object/array line.
    data = None
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if not line or line[0] not in "{[":
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
    if data is None and proc.returncode != 0:
        err = (proc.stderr or "").strip() or f"exit {proc.returncode}"
        _warn(f"CBM CLI {tool}: {err}")
    return data


def _cbm_resolve_project(root: str | None) -> str | None:
    data = _cbm_cli("list_projects", {})
    if not isinstance(data, dict):
        return None
    projects = data.get("projects") or []
    if not isinstance(projects, list) or not projects:
        return None
    if root:
        root_norm = os.path.normcase(os.path.abspath(root)).replace("\\", "/")
        for p in projects:
            if not isinstance(p, dict):
                continue
            rp = (p.get("root_path") or "").replace("\\", "/")
            if os.path.normcase(os.path.abspath(rp)) == root_norm or root_norm in os.path.normcase(
                os.path.abspath(rp)
            ):
                name = p.get("name")
                if name:
                    return str(name)
        # fallback: match by path fragment
        leaf = os.path.basename(root.rstrip("\\/"))
        for p in projects:
            if not isinstance(p, dict):
                continue
            rp = (p.get("root_path") or "").replace("\\", "/")
            if leaf and leaf.lower() in rp.lower():
                name = p.get("name")
                if name:
                    return str(name)
    first = projects[0]
    if isinstance(first, dict) and first.get("name"):
        return str(first["name"])
    return None


def _cbm_query_from_prompt(raw: str) -> str:
    paths = _CBM_PATH_RE.findall(raw)[:6]
    idents: list[str] = []
    seen: set[str] = set()
    for tok in _CBM_IDENT_RE.findall(raw):
        low = tok.lower()
        if low in _CBM_STOP or low in seen:
            continue
        seen.add(low)
        idents.append(tok)
        if len(idents) >= 10:
            break
    query = " ".join(paths + idents).strip()
    return query[:220] if query else "main"


def scan_cbm_for_prompt(raw_prompt: str, *, limit: int = 8) -> str:
    """Best-effort CBM search_graph summary for refine enrichment. Empty on failure."""
    root = _repo_root_guess()
    project = _cbm_resolve_project(root)
    if not project:
        return ""
    query = _cbm_query_from_prompt(raw_prompt)
    data = _cbm_cli(
        "search_graph",
        {"project": project, "query": query, "limit": limit},
        timeout_sec=30.0,
    )
    if not isinstance(data, dict):
        return ""
    results = data.get("results") or []
    if not isinstance(results, list) or not results:
        return f"(CBM project={project}; query={query!r}; no hits)"
    lines = [f"project={project}", f"query={query!r}"]
    for item in results[:limit]:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or "?"
        label = item.get("label") or ""
        path = item.get("file_path") or ""
        qn = item.get("qualified_name") or ""
        start = item.get("start_line")
        end = item.get("end_line")
        loc = f":{start}-{end}" if start is not None else ""
        lines.append(f"- [{label}] {name} @ {path}{loc}" + (f" ({qn})" if qn else ""))
    return "\n".join(lines)


def prepare_refine_user_message(
    raw_prompt: str,
    *,
    scan_cbm: bool = False,
    include_agent_context: bool = False,
    agent_context_extra: str = "",
    log_text: str = "",
) -> str:
    """Wrap raw prompt with optional AGENT_CONTEXT / CBM_SCAN / OPTIONAL_LOG for the LLM.

    OPTIONAL_LOG / USER_LOG_DUMP is injected only when ``log_text`` is non-empty after
    strip. If absent, the model must omit LOG entirely — never promote USER_RAW_PROMPT
    into a LOG fence.
    """
    raw_prompt = (raw_prompt or "").strip()
    log_text = (log_text or "").strip()
    sections: list[str] = []
    if include_agent_context or (agent_context_extra or "").strip():
        ctx = gather_agent_context(extra=agent_context_extra)
        if ctx:
            sections.append(
                "AGENT_CONTEXT (read-only project/agent facts scanned from the repo; "
                "do not invent beyond this):\n"
                + ctx
            )
        else:
            sections.append(
                "AGENT_CONTEXT: unavailable (no AGENTS.md / handoff / sessions index)."
            )
    if scan_cbm:
        # Prefer scanning against task + log so CBM query picks up error symbols too.
        cbm_src = raw_prompt
        if log_text:
            cbm_src = (raw_prompt + "\n" + log_text).strip()
        cbm = scan_cbm_for_prompt(cbm_src)
        if cbm:
            sections.append(
                "CBM_SCAN (symbols/paths from codebase-memory; do not invent paths beyond this):\n"
                + cbm
            )
        else:
            sections.append(
                "CBM_SCAN: unavailable or empty (fail soft — refine without CBM facts)."
            )
    if log_text:
        # Cap oversized dumps; keep verbatim for LOG fencing by the model.
        dump = log_text
        max_log = 12000
        if len(dump) > max_log:
            dump = dump[:max_log].rstrip() + "\n…(truncated)"
        sections.append(
            "OPTIONAL_LOG — this dedicated Error/Debug/Log dump is the ONLY source for a "
            "LOG/ERROR section. Quote VERBATIM under LOG; never treat as TASK/REQUIREMENTS. "
            "If this block were absent, omit LOG in the brief entirely:\n"
            "```\nLOG:\n"
            + dump
            + "\n```"
        )
    if not sections:
        # No enrichments and no log: plain raw only. Model must still omit LOG
        # (SYSTEM_PROMPT: LOG only when OPTIONAL_LOG block is present).
        return raw_prompt
    return (
        "\n\n".join(sections)
        + "\n\n---\nUSER_RAW_PROMPT (user ask / narrative ONLY — map to TASK, CONTEXT, "
        "FILES, REQUIREMENTS, CONSTRAINTS, CODE, OUTPUT. NEVER copy this block into LOG. "
        "Bug symptoms and package paths here are not logs):\n"
        + raw_prompt
    )


def _self_check_empty_log_omits_dump() -> None:
    """Tiny unit-style check: empty/whitespace log_text must not inject OPTIONAL_LOG."""
    sample = (
        r"D:\gits\streaming\adv_2020\Packages\com.stove.stovelink is an modify version "
        "of Unity Render Streaming.\n"
        "A Game Developer use our package... video totally black... "
        "If our package turned off, the video can be seen normally"
    )
    # Detect the injected section header, not incidental mentions in scanned handoff text.
    opt_hdr = "OPTIONAL_LOG — this dedicated Error/Debug/Log dump"

    def _injected_log(msg: str) -> bool:
        return opt_hdr in msg or "```\nLOG:" in msg

    for log in ("", "   ", "\n\t  \n"):
        msg = prepare_refine_user_message(sample, log_text=log)
        assert not _injected_log(msg), "empty log must not inject OPTIONAL_LOG / fenced LOG"
    with_log = prepare_refine_user_message(sample, log_text="NullReferenceException at Foo.cs:1")
    assert opt_hdr in with_log and "```\nLOG:" in with_log
    assert "USER_RAW_PROMPT" in with_log
    # Enrichments with empty log: still no OPTIONAL_LOG inject; raw labeled, not as LOG.
    # Use CLI-only extra so we do not depend on repo handoff content.
    msg_ctx = prepare_refine_user_message(
        sample, log_text="", include_agent_context=False, agent_context_extra="note: test"
    )
    assert not _injected_log(msg_ctx), "empty log + context must not inject OPTIONAL_LOG"
    assert "USER_RAW_PROMPT" in msg_ctx
    assert "NEVER copy this block into LOG" in msg_ctx
    assert sample in msg_ctx


# Placeholder/stub markers a local model emits when it HALLUCINATES a CODE section -
# inventing file contents the raw prompt never had (e.g. compressing a task that merely
# NAMES refine_prompt.py into a fake stub of that file). The SYSTEM_PROMPT forbids this, but
# a 30B local model still slips occasionally, so this is the deterministic safety net: any
# fenced block built around one of these markers is dropped wholesale (along with its CODE:
# header). A genuine verbatim snippet from the raw prompt never consists of these phrases.
_PLACEHOLDER_MARKERS = re.compile(
    r"existing code here"
    r"|\.\.\.\s*existing"
    r"|#\s*\.\.\.\s*$"
    r"|your code here"
    r"|rest of (the )?(file|code)"
    r"|#\s*TODO:?\s*implement"
    r"|//\s*existing"
    r"|#\s*existing code"
    r"|#\s*[\w./\\-]+\s+content",   # e.g. "# refine_prompt.py content"
    re.IGNORECASE | re.MULTILINE,
)

# An optional "CODE:" bullet header immediately followed by one fenced ``` block. Leading
# whitespace on the fences is tolerated (the model may nest the block under a bullet).
_CODE_SECTION_RE = re.compile(
    r"(^[ \t]*[-*]?[ \t]*CODE:[ \t]*\n+)?[ \t]*```[^\n]*\n.*?\n[ \t]*```[ \t]*\n?",
    re.DOTALL | re.MULTILINE | re.IGNORECASE,
)



def _close_response_quietly(response) -> None:
    try:
        if response is not None:
            response.close()
    except Exception:
        pass
def _strip_placeholder_code(text: str) -> str:
    """Drop fenced code blocks the local model fabricated - ones containing stub/placeholder
    markers. Keeps every other block (real verbatim code) untouched. Only applied to MODEL
    output, never to the raw-prompt fallback (that's the user's own text, preserved as-is)."""
    def _drop(m):
        return "" if _PLACEHOLDER_MARKERS.search(m.group(0)) else m.group(0)
    cleaned = _CODE_SECTION_RE.sub(_drop, text)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def refine_prompt(
    raw_prompt: str,
    model: str = DEFAULT_MODEL,
    cancel_event: threading.Event | None = None,
    *,
    scan_cbm: bool = False,
    include_agent_context: bool = False,
    agent_context_extra: str = "",
    log_text: str = "",
) -> str:
    user_message = prepare_refine_user_message(
        raw_prompt,
        scan_cbm=scan_cbm,
        include_agent_context=include_agent_context,
        agent_context_extra=agent_context_extra,
        log_text=log_text,
    )
    payload = {
        "model": model,
        "prompt": user_message,
        "system": SYSTEM_PROMPT,
        # Stream so we get live progress instead of one silent blocking read — a cold
        # model load otherwise looks like a hang.
        "stream": True,
        # A compressed brief is short; a low ceiling bounds worst-case latency so a
        # big local model can't run away to the socket timeout on a long generation.
        "options": {"temperature": 0.2, "num_predict": 2048}
    }

    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(OLLAMA_URL, data=data, headers={'Content-Type': 'application/json'})
    # Per-READ socket timeout: if no bytes arrive for this long the connection is
    # treated as stalled (covers a hung server / a cold load that never finishes).
    timeout = CONFIG["ollama"].get("timeout_sec", 300)

    _log(f"[refine_prompt] model={model}  endpoint={OLLAMA_URL}  read-timeout={timeout}s")
    _log("[refine_prompt] sending request (first run loads the model - this can take a while)...")

    start = time.monotonic()
    state = {"first": False, "chunks": 0, "chars": 0}
    stop = threading.Event()
    active_response = {"response": None}

    def cancel_watcher() -> None:
        while not stop.wait(0.1):
            if cancel_event is None or not cancel_event.is_set():
                continue
            _close_response_quietly(active_response["response"])
            return

    def heartbeat():
        # Visible liveness every 5s, both while the model loads and while it streams.
        while not stop.wait(5):
            if cancel_event is not None and cancel_event.is_set():
                return
            el = int(time.monotonic() - start)
            if state["first"]:
                _log(f"  ...streaming: {state['chars']} chars / {state['chunks']} chunks, {el}s elapsed")
            else:
                _log(f"  ...waiting for first token (model loading?), {el}s elapsed")

    hb = threading.Thread(target=heartbeat, daemon=True)
    hb.start()
    if cancel_event is not None:
        threading.Thread(target=cancel_watcher, daemon=True).start()

    # Refinement is an optimization, not a hard dependency: on any failure (stall,
    # connection refused, bad JSON) fall back to the RAW prompt so stdout stays
    # usable and the pipeline never breaks.
    # NB: a read timeout raises TimeoutError (an OSError), NOT urllib's URLError.
    parts = []
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            active_response["response"] = response
            for line in response:
                if cancel_event is not None and cancel_event.is_set():
                    stop.set()
                    _close_response_quietly(response)
                    _warn("refine cancelled; returning the RAW prompt unrefined.")
                    return raw_prompt
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                tok = obj.get("response", "")
                if tok:
                    if not state["first"]:
                        state["first"] = True
                        _log(f"  first token after {time.monotonic() - start:.1f}s - generating...")
                    parts.append(tok)
                    state["chunks"] += 1
                    state["chars"] += len(tok)
                if obj.get("done"):
                    break
                if cancel_event is not None and cancel_event.is_set():
                    stop.set()
                    _close_response_quietly(response)
                    _warn("refine cancelled; returning the RAW prompt unrefined.")
                    return raw_prompt
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        stop.set()
        if cancel_event is not None and cancel_event.is_set():
            _warn("refine cancelled; returning the RAW prompt unrefined.")
            return raw_prompt
        _warn(f"Ollama at {OLLAMA_URL} unavailable or stalled (no data for {timeout}s): {e}")
        _warn(f"Returning the RAW prompt unrefined. Warm the model first: ollama run {model}")
        return raw_prompt
    except Exception as e:
        # cancel_watcher() closes `response` from another thread to unstick a
        # blocking read. That close can raise types outside the network-error
        # hierarchy above (e.g. AttributeError from http.client internals,
        # observed on Windows) depending on Python/OS. This function's
        # contract is "never crash the pipeline" - treat any exception here
        # as the same cancel/fallback path instead of letting it propagate.
        stop.set()
        if cancel_event is not None and cancel_event.is_set():
            _warn("refine cancelled; returning the RAW prompt unrefined.")
            return raw_prompt
        _warn(f"Ollama request failed unexpectedly: {e}")
        _warn("Returning the RAW prompt unrefined.")
        return raw_prompt
    finally:
        stop.set()
        _close_response_quietly(active_response["response"])

    if cancel_event is not None and cancel_event.is_set():
        _warn("refine cancelled; returning the RAW prompt unrefined.")
        return raw_prompt

    refined = "".join(parts).strip()
    refined = _strip_placeholder_code(refined)   # scrub any hallucinated stub CODE block
    elapsed = time.monotonic() - start
    if refined:
        _log(f"[refine_prompt] done: {len(refined)} chars in {elapsed:.1f}s")
        return refined
    _warn("empty response from Ollama; returning the raw prompt unrefined.")
    return raw_prompt
def _cli_confirm(prompt: str) -> bool:
    _warn(prompt)
    try:
        reply = input("Install/configure now? [y/N]: ").strip().lower()
    except EOFError:
        return False
    return reply in ("y", "yes")


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Clarify + compress prompts (local LLM) so cloud agents get unambiguous English "
            "briefs and waste fewer tokens. Also reports Caveman / CBM agent-stack readiness."
        )
    )
    parser.add_argument("prompt", nargs="*", help="The raw prompt string (if not using stdin)")
    parser.add_argument("--model", "-m", default=DEFAULT_MODEL, help=f"Ollama model to use (default: {DEFAULT_MODEL})")
    parser.add_argument(
        "--backend", "-b",
        choices=["ollama", "none"],
        default="ollama",
        help="ollama (local), or none (passthrough, no LLM). Default: ollama",
    )
    parser.add_argument(
        "--require-agent-stack",
        action="store_true",
        help="Exit if Caveman skill / CBM MCP are missing after an optional install attempt.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Print Caveman / CBM detection status and exit.",
    )
    parser.add_argument(
        "--install-agent-stack",
        action="store_true",
        help="Run the packaged cross-platform agent-stack installer (with confirm) and exit.",
    )
    parser.add_argument(
        "--scan-cbm",
        action="store_true",
        help="Before refine, query codebase-memory-mcp (CBM) for related symbols/paths and inject a short summary (fail soft). Gate UI defaults this ON.",
    )
    parser.add_argument(
        "--include-agent-context",
        action="store_true",
        help="Before refine, scan AGENTS.md / .agent/90-handoff.md / recent sessions index. Gate UI always does this.",
    )
    parser.add_argument(
        "--agent-context",
        default="",
        help="Optional CLI-only extra agent/project context text (gate UI does not offer paste).",
    )
    parser.add_argument(
        "--log",
        default="",
        help="Optional error/debug/log dump (lands in LOG section, not TASK). Gate UI has a dedicated box.",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="Run tiny empty-log / labeling checks and exit (no Ollama).",
    )

    args = parser.parse_args()

    if args.self_check:
        try:
            _self_check_empty_log_omits_dump()
        except AssertionError as e:
            _err(f"self-check failed: {e}")
            sys.exit(1)
        print("self-check OK: empty log omits OPTIONAL_LOG; raw never labeled as LOG")
        sys.exit(0)

    if args.status:
        # When stack is OK, print status only — never the install guide (that dump was
        # pasted back into refine and misread as the TASK).
        status = detect_agent_stack()
        print(format_agent_stack_status(status, include_guide=not status["ok"]))
        sys.exit(0 if status["ok"] else 1)

    if args.install_agent_stack:
        try:
            install_agent_stack(_cli_confirm)
        except RuntimeError as e:
            _err(str(e))
            sys.exit(1)
        print(format_agent_stack_status())
        sys.exit(0)

    try:
        ensure_agent_defaults(_cli_confirm, required=args.require_agent_stack)
    except RuntimeError as e:
        _err(str(e))
        sys.exit(1)

    raw_prompt = ""

    # Check if stdin has data (piped)
    if not sys.stdin.isatty():
        raw_prompt = sys.stdin.read().strip()

    # Also append any positional arguments
    if args.prompt:
        raw_prompt += " " + " ".join(args.prompt)

    raw_prompt = raw_prompt.strip()

    if not raw_prompt:
        _err("No prompt provided. Provide a prompt via arguments or stdin.")
        parser.print_help(sys.stderr)
        sys.exit(1)

    scan_cbm = bool(args.scan_cbm)
    include_agent_context = bool(args.include_agent_context) or bool(args.agent_context.strip())
    log_text = (args.log or "").strip()
    if args.backend == "none":
        # Passthrough still applies enrichment so stdout stays useful for paste-through.
        refined = prepare_refine_user_message(
            raw_prompt,
            scan_cbm=scan_cbm,
            include_agent_context=include_agent_context,
            agent_context_extra=args.agent_context,
            log_text=log_text,
        )
    else:
        refined = refine_prompt(
            raw_prompt,
            args.model,
            scan_cbm=scan_cbm,
            include_agent_context=include_agent_context,
            agent_context_extra=args.agent_context,
            log_text=log_text,
        )

    # Caveman reply style + CBM-first discovery come from the agent environment
    # (skill + MCP), not from text injected into this brief.
    print(refined)

if __name__ == "__main__":
    main()
