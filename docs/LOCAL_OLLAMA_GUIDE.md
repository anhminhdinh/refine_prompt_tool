# refine_prompt.py - local Ollama guide

`refine_prompt.py` is the clarity-first rewrite step for the prompt tool. It takes a raw prompt (English, Vietnamese, Korean, or mixed), produces a clear English caveman-style brief for a cloud coding agent, and preserves paths / code / ids verbatim.

Use this guide when you want the tool to run against **Ollama on your machine** instead of a cloud API.

Caveman reply style and CBM-first discovery are **agent environment** concerns (skill + MCP). They are not injected into the brief. The gate UI shows stack readiness and can Install / fix when helpers are available.

---

## Recommended flow: desktop gate

The desktop gate is the easiest way to use the tool because it lets you review the clarified brief before copying it onward.

```powershell
.\RefinePromptGate.ps1
```

Linux/macOS:

```bash
bash ./RefinePromptGate.sh
```

macOS double-click:

```bash
./RefinePromptGate.command
```

Direct Python fallback:

```bash
python refine_prompt_gate.py
```

1. Paste or type the raw prompt (EN / VI / KO / mixed).
2. Optionally paste errors/status dumps into **Error / Debug / Log** (→ `LOG:`, never TASK). Leave it empty → **no LOG section** (raw narrative stays TASK/CONTEXT/FILES).
3. Select the Ollama target from the box.
4. Leave **Scan project (CBM)** ON unless you want agent-context-only enrich (agent context is always scanned).
5. Click **Refine**.
6. Review the clarified brief in the output area.
7. Click **Confirm** to copy the final brief to the clipboard.
8. Paste it into your coding agent and send.

If no Ollama target is available, the selection box shows:

`Install Ollama or configure a cloud API`

That means you still need to install Ollama or fix the local configuration.

---

## Install Ollama

1. Install Ollama for your platform from the Ollama website.
2. Start the Ollama service.
3. Pull a model that can handle prompt rewriting well.

Example:

```powershell
ollama pull qwen3-coder:30b
```

If you want a lighter model, use a smaller instruct model that is already available on your machine.

---

## Configure `.userconfig`

The tool looks for the local Ollama settings in `.userconfig`.

Make sure the `ollama` block points at the running Ollama endpoint and the model you want to use:

```jsonc
"ollama": {
  "generate_url": "http://localhost:11434/api/generate",
  "llm_model": "qwen3-coder:30b"
}
```

When both values are present, the main UI can show the local Ollama target in its selection box.

---

## Run with Ollama

### From the gate UI

Use the desktop gate if you want the full review flow.

- Enter the raw prompt.
- Choose the Ollama target.
- Click **Refine**.
- Wait for the progress bar and log updates.
- Use **Cancel refine** if the run is taking too long.

### From the script

If you want to run the clarity step without the full gate, invoke the Python script directly from the repo root (or distribution `scripts/`).

```powershell
python refine_prompt.py "your raw prompt here"
```

The script uses the local Ollama configuration in `.userconfig`.

#### `--log` (text, not a path)

There is **no** `--log-file`. Pass the dump as a string. For a file, use `Get-Content -Raw`:

```powershell
python refine_prompt.py "fix the spawn bug" --log "NullReferenceException at HexGrid.cs:120"

python refine_prompt.py "fix the spawn bug" --log (Get-Content .\error.txt -Raw)

python refine_prompt.py "wire fog of war" `
  --include-agent-context `
  --scan-cbm `
  --log (Get-Content .\build.log -Raw)
```

Related CLI flags: `--scan-cbm`, `--include-agent-context`, `--agent-context "…"` (CLI-only paste; gate has no paste box), `--status`, `--install-agent-stack`.

---

## What the output includes

The refined result is the clarified brief only (TASK / LOG / CONTEXT / FILES / …). **TASK** is the user's real ask; diagnostic dumps stay under fenced **LOG** / **ERROR**. It does **not** prepend Caveman or CBM directive text — those come from your installed agent skill / MCP.
`REQUIREMENTS` and `CONSTRAINTS` are explicit-only: include only direct user statements. If details are missing, put them in `OPEN_QUESTIONS` instead of inferring requirements.

Optional enrich:
- Gate UI always scans project agent context (`AGENTS.md`, `.agent/90-handoff.md`, recent `.agent/sessions/index.md` lines). No paste box.
- **Scan project (CBM)** checkbox defaults ON (fail soft if CBM unavailable).
- **Error / Debug / Log** box — optional dumps → fenced `LOG:`, never TASK. Empty box → omit LOG entirely (`--self-check` covers this).
- CLI: `--include-agent-context`, `--scan-cbm`, `--log "…"`, optional `--agent-context "…"`.

`python refine_prompt.py --status` prints Caveman/CBM readiness. When both are OK it does **not** print the install guide.

---

## Troubleshooting

- `Install Ollama or configure a cloud API`: Ollama is not configured or the target list is empty.
- No response from the tool: make sure Ollama is running and the model name matches what you pulled.
- Wrong model picked: update the `ollama.llm_model` value in `.userconfig`.
- Slow response: use a smaller Ollama model or a machine with more RAM / VRAM.
- Agent stack MISSING in the gate: click Install / fix inside a HexaFleetGodot checkout, or Show install guide on a bare portable copy.

---

## Quick checklist

- Ollama installed
- Ollama service running
- Model pulled
- `.userconfig` updated
- Ollama target visible in the selection box
- Refine button enabled
