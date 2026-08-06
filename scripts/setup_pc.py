"""Offline setup validation for Refine Prompt Tool."""

from __future__ import annotations

import argparse
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys


TOOL_ROOT = Path(__file__).resolve().parent.parent
SOURCES = (
    "userconfig.py",
    "logutil.py",
    "refine_prompt.py",
    "refine_prompt_gate.py",
    "refine_prompt_gemini.py",
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the Refine Prompt installation.")
    parser.add_argument("--skip-config", action="store_true")
    args = parser.parse_args()

    config = TOOL_ROOT / ".userconfig"
    example = TOOL_ROOT / ".userconfig.example"
    if not args.skip_config and not config.exists():
        shutil.copyfile(example, config)
        print("Created .userconfig from .userconfig.example")

    try:
        for relative_path in SOURCES:
            py_compile.compile(str(TOOL_ROOT / relative_path), doraise=True)
    except py_compile.PyCompileError as exc:
        print(f"ERROR: Python compilation failed: {exc}", file=sys.stderr)
        return 1

    try:
        import tkinter  # noqa: F401
    except ImportError:
        hint = " On Debian/Ubuntu: sudo apt install python3-tk" if sys.platform.startswith("linux") else ""
        print(f"ERROR: Tkinter is required for the desktop UI.{hint}", file=sys.stderr)
        return 1

    result = subprocess.run([sys.executable, str(TOOL_ROOT / "refine_prompt.py"), "--self-check"])
    if result.returncode != 0:
        return result.returncode

    if shutil.which("ollama"):
        print("Ollama detected (optional local target).")
    else:
        print("Ollama not detected; configure a cloud target or install Ollama later.")
    print("Refine Prompt setup check passed. No external packages were installed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())