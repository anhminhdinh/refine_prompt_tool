# Installation

## Requirements

- Python 3.10 or newer on `PATH`
- Tkinter for the desktop UI (`python3-tk` on Debian/Ubuntu)
- Optional: Ollama and a pulled local model
- Optional: an API key for an OpenAI-compatible cloud service
- Optional: Caveman skill and codebase-memory-mcp (packaged installer included)

The Python tool itself has no third-party package dependencies.

## Clone

Standalone:

```bash
git clone https://github.com/anhminhdinh/refine_prompt_tool.git
cd refine_prompt_tool
```

As a submodule of `anhminhdinh/hexafleet_godot`:

```bash
git clone --recurse-submodules https://github.com/anhminhdinh/hexafleet_godot.git
cd hexafleet_godot/refine_prompt_tool
```

For an existing parent checkout:

```bash
git submodule update --init --recursive refine_prompt_tool
```

## Configure

The tool checks for configuration in this order:

1. `refine_prompt_tool/.userconfig`
2. `refine_prompt_tool/.userconfig.example`
3. Built-in Ollama defaults

Parent-project configuration is intentionally ignored so the tool behaves consistently as a standalone checkout and as a submodule.

For persistent standalone settings:

```powershell
Copy-Item .userconfig.example .userconfig
```

```bash
cp .userconfig.example .userconfig
```

Do not commit `.userconfig`, `.userconfig_gemini`, API keys, or `.env` files.

## Launch the UI

Windows:

```powershell
.\RefinePromptGate.ps1
```

Linux or macOS:

```bash
bash ./RefinePromptGate.sh
```

macOS double-click entry:

```bash
./RefinePromptGate.command
```

Direct Python:

```bash
python refine_prompt_gate.py
```

The UI enables Refine only when an Ollama or configured cloud target is available.

## Use the CLI

```bash
python refine_prompt.py "Fix reconnect so it restores the existing fleet"
```

```bash
cat prompt.txt | python refine_prompt.py --scan-cbm --include-agent-context
```

Cloud refinement is available through the UI. The command-line refiner uses Ollama or `--backend none` passthrough.

## Refine Prompt Setup Check

The setup scripts are offline and limited to this tool. They create `.userconfig` from the example when missing, verify Python 3.10+ and Tkinter, compile the Python sources, and run the built-in self-check.

Windows:

```powershell
.\scripts\setup_pc.ps1
```

Linux/macOS:

```bash
./scripts/setup_pc.sh
```

Direct Python:

```bash
python scripts/setup_pc.py
```

Use `-SkipConfig` on PowerShell or `--skip-config` with shell/Python to validate without creating `.userconfig`. These scripts do not install Caveman, CBM, Ollama, Python packages, or other external software.

## Packaged Agent-Stack Installers

All installer scripts referenced by the UI and CLI ship in this repository.

Windows:

```powershell
.\scripts\install_agent_stack.ps1
```

Linux:

```bash
./scripts/install_agent_stack.sh
```

macOS:

```bash
./scripts/install_agent_stack.command
```

Cross-platform core and safe validation:

```bash
python scripts/install_agent_stack.py --dry-run
```

The agent-stack installers are separate from `setup_pc`; they run only when explicitly selected from the UI/CLI or invoked directly.

The installer downloads the official OS-specific codebase-memory-mcp installer and uses `npx` for the Caveman skill. Python 3.10+ is required; Node.js/npx is required only for Caveman. Missing Caveman/CBM integration remains a soft warning unless `--require-agent-stack` is used.

## Host Integration

When used as a submodule, the tool optionally discovers host `AGENTS.md` and `.agent` context. Configuration remains local to the tool, and host setup scripts are not required.

## Guides

- [Complete user guide in English, Vietnamese, and Korean](USER_GUIDE.md)
- [Local Ollama setup](LOCAL_OLLAMA_GUIDE.md)
- [Cloud setup](CLOUD_GUIDE.md)
- [Legacy Gemini CLI](GEMINI_GUIDE.md)
