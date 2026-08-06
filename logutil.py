"""logutil.py - shared, ollama-style logging for the scripts/ toolchain.

Log line format mirrors the Ollama server log: timestamp + level + message, e.g.

    2026-06-16 14:03:21 - INFO - sending request to model

ALL log output goes to STDERR so STDOUT stays clean for the scripts that emit a
real result to stdout (refine_prompt.py -> the refined prompt; generate_commit.py
-> the commit body; mem0_query.py -> search results). This module only standardizes
the *messages*; it never changes a script's stdout contract or control flow.

Usage:
    from logutil import info, warn, error, debug, build_step, heartbeat
    info("doing X")
    warn("X looks off")
    error("X failed: %s", err)
    with build_step("compile DLL"):
        ...                       # logs start + "Completed ... in N.NNs"
    with heartbeat("streaming", state=st):
        ...                       # liveness line every 5s while a long op runs

Verbosity: DEBUG lines show when env SCRIPTS_VERBOSE is unset/"1"/"true"; set
SCRIPTS_VERBOSE=0 to drop them. INFO/WARN/ERROR always show.
"""
import json
import logging
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager

# Matches the user's reference style: "%(asctime)s - %(levelname)s - %(message)s".
_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
_DATEFMT = "%Y-%m-%d %H:%M:%S"

# Use the spec's short level names (INFO / WARN / ERROR) instead of logging's
# default "WARNING", so Python and the PowerShell LogUtil.ps1 emit identical levels.
logging.addLevelName(logging.WARNING, "WARN")

_VERBOSE = os.environ.get("SCRIPTS_VERBOSE", "1").strip().lower() not in ("0", "false", "no", "")


def get_logger(name="scripts"):
    """Return a stderr logger with the ollama-style format. Idempotent: repeated
    calls reuse the same handler so importing this from many modules never
    duplicates lines. propagate=False keeps us independent of the root logger
    (mem0_query.py pins the root logger to CRITICAL to mute telemetry)."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter(_FORMAT, datefmt=_DATEFMT))
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG if _VERBOSE else logging.INFO)
        logger.propagate = False
    return logger


_log = get_logger()


def info(msg, *args):
    _log.info(msg, *args)


def warn(msg, *args):
    _log.warning(msg, *args)


def error(msg, *args):
    _log.error(msg, *args)


def debug(msg, *args):
    _log.debug(msg, *args)


@contextmanager
def build_step(name):
    """Verbose build-step wrapper for a long operation: logs "Starting <name>",
    runs the block, then "Completed <name> in N.NNs". On exception it logs
    "FAILED <name> after N.NNs" and re-raises — control flow is unchanged."""
    info("Starting %s", name)
    start = time.monotonic()
    try:
        yield
    except BaseException:
        error("FAILED %s after %.2fs", name, time.monotonic() - start)
        raise
    else:
        info("Completed %s in %.2fs", name, time.monotonic() - start)


@contextmanager
def heartbeat(label, interval=5, state=None):
    """Emit a liveness line every `interval` seconds on a daemon thread until the
    block exits, so a long op (cold model load, token stream) doesn't look hung.

    Pass a mutable `state` dict to surface stream progress; recognized keys:
    state["first"] (bool, first token seen), state["chars"], state["chunks"]."""
    start = time.monotonic()
    stop = threading.Event()

    def beat():
        while not stop.wait(interval):
            el = int(time.monotonic() - start)
            if state and state.get("first"):
                info("  ...%s: %d chars / %d chunks, %ds elapsed",
                     label, state.get("chars", 0), state.get("chunks", 0), el)
            else:
                info("  ...%s, %ds elapsed", label, el)

    t = threading.Thread(target=beat, daemon=True)
    t.start()
    try:
        yield
    finally:
        stop.set()


def stream_ollama(prompt, model, url, system=None, options=None, timeout=300, label="ollama"):
    """Stream a generation from Ollama with live, refine_prompt-style progress on
    stderr: model/endpoint banner, first-token latency, a streaming heartbeat
    (chars / chunks / elapsed every 5s), and a done line. Returns the full text, or
    "" on any failure (unreachable / stalled / bad JSON) — callers treat "" as fail.

    Example output:
        [<label>] model=qwen3-coder:30b  endpoint=http://localhost:11434/api/generate  read-timeout=300s
        [<label>] sending request (first run loads the model - this can take a while)...
          first token after 4.4s - generating...
          ...streaming: 102 chars / 21 chunks, 5s elapsed
        [<label>] done: 968 chars in 12.4s
    """
    payload = {"model": model, "prompt": prompt, "stream": True}
    if system is not None:
        payload["system"] = system
    if options:
        payload["options"] = options
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})

    info("[%s] model=%s  endpoint=%s  read-timeout=%ss", label, model, url, timeout)
    info("[%s] sending request (first run loads the model - this can take a while)...", label)

    start = time.monotonic()
    state = {"first": False, "chunks": 0, "chars": 0}
    parts = []
    # heartbeat() reads state["first"]/chars/chunks → emits the "...streaming:" lines.
    with heartbeat("streaming", state=state):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                for line in response:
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
                            info("  first token after %.1fs - generating...", time.monotonic() - start)
                        parts.append(tok)
                        state["chunks"] += 1
                        state["chars"] += len(tok)
                    if obj.get("done"):
                        break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            error("[%s] Ollama at %s unavailable or stalled (no data for %ss): %s", label, url, timeout, e)
            return ""

    text = "".join(parts).strip()
    info("[%s] done: %d chars in %.1fs", label, len(text), time.monotonic() - start)
    return text
