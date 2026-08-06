# Refine Prompt Tool

A cross-platform prompt clarification tool for coding-agent workflows.

Write the request in English, Vietnamese, Korean, or mixed language. The tool produces a concise English brief while preserving code, paths, identifiers, and diagnostic logs verbatim.

## Features

- Guided desktop UI with English, Vietnamese, and Korean interface languages
- Local Ollama and configured OpenAI-compatible cloud targets
- Goal, Problem, Evidence, and Correction request fields
- Progress, live logs, cancellation, review, and clipboard confirmation
- Local command-line workflow with stdin, CBM scanning, agent context, and log input
- Windows, Linux, and macOS launchers

## Quick Start

Requirements: Python 3.10+ with Tkinter for the desktop UI. Ollama and cloud credentials are optional; configure at least one target to enable refinement.

Windows:

```powershell
.\RefinePromptGate.ps1
```

Linux or macOS:

```bash
bash ./RefinePromptGate.sh
```

Command line with local Ollama:

```bash
python refine_prompt.py "Fix reconnect so it restores the existing fleet"
```

Copy `.userconfig.example` to `.userconfig` for persistent local/cloud target configuration. `.userconfig` and API keys are intentionally ignored by Git.

## Documentation

- [Complete user guide: English / Vietnamese / Korean](docs/USER_GUIDE.md)
- [Installation](docs/INSTALL.md)
- [Local Ollama setup](docs/LOCAL_OLLAMA_GUIDE.md)
- [Cloud setup](docs/CLOUD_GUIDE.md)
- [Legacy Gemini CLI](docs/GEMINI_GUIDE.md)

## Tool Setup Check

These offline scripts only validate Refine Prompt itself: Python 3.10+, Tkinter, source compilation, self-check, and local configuration creation.

- Windows: `.\scripts\setup_pc.ps1`
- Linux/macOS: `./scripts/setup_pc.sh`
- Cross-platform core: `python scripts/setup_pc.py`

They do not download or install external packages.

## Optional Agent-Stack Installers

Caveman and codebase-memory-mcp are separate optional integrations:

- Windows: `.\scripts\install_agent_stack.ps1`
- Linux: `./scripts/install_agent_stack.sh`
- macOS: `./scripts/install_agent_stack.command`
- Cross-platform core: `python scripts/install_agent_stack.py`

Use `--dry-run` (`-DryRun` in PowerShell) to inspect optional installation without changing the machine.

## Host Project Integration

When used as a submodule, the tool can optionally discover host `AGENTS.md` and agent handoff files for prompt context. Configuration remains local to `refine_prompt_tool`; a parent `.userconfig` is not loaded.

The `anhminhdinh/hexafleet_godot` project includes this repository at `refine_prompt_tool/`.
