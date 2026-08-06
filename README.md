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

## Included Agent-Stack Installers

The repository includes every installer referenced by the CLI and UI:

- Windows: `.\scripts\install_agent_stack.ps1`
- Linux: `./scripts/install_agent_stack.sh`
- macOS: `./scripts/install_agent_stack.command`
- Cross-platform core: `python scripts/install_agent_stack.py`
- Compatibility: `scripts/setup_pc.ps1` and `scripts/setup_pc.sh`

Use `--dry-run` (`-DryRun` in PowerShell) to inspect installation without changing the machine.

## Host Project Integration

When used as a submodule, the tool can optionally discover the host `.userconfig`, `AGENTS.md`, and agent handoff files. Installer execution does not depend on host scripts.

The `anhminhdinh/hexafleet_godot` project includes this repository at `refine_prompt_tool/`.
