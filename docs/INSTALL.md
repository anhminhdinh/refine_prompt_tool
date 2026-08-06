# Installation

## Requirements

- Python 3.10 or newer on `PATH`
- Tkinter for the desktop UI
- Optional: Ollama and a pulled local model
- Optional: an API key for an OpenAI-compatible cloud service
- Optional host integration: Caveman skill and codebase-memory-mcp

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
2. A `.userconfig` in a parent/host project
3. `refine_prompt_tool/.userconfig.example`
4. Built-in Ollama defaults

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

## Host Integration

When this repository is located beside a host `scripts/` folder, it discovers:

- Host `.userconfig` while still preferring a local tool config
- Host `AGENTS.md` and `.agent` context
- `scripts/install_agent_stack.ps1`
- `scripts/setup_pc.ps1 -AgentStackOnly`

Missing Caveman/CBM integration is a soft warning unless `--require-agent-stack` is used.

## Guides

- [Complete user guide in English, Vietnamese, and Korean](USER_GUIDE.md)
- [Local Ollama setup](LOCAL_OLLAMA_GUIDE.md)
- [Cloud setup](CLOUD_GUIDE.md)
- [Legacy Gemini CLI](GEMINI_GUIDE.md)
