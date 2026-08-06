# refine_prompt.py - cloud guide

`refine_prompt.py` (and the desktop gate) can refine prompts through a cloud OpenAI-compatible API. This guide focuses on the cloud-target workflow so you can keep the same clarity-first brief while choosing where the rewrite model runs.

Primary purpose remains: avoid miscommunication that wastes coding-agent tokens (EN / VI / KO → clear English; paths/code verbatim).

Caveman reply style and CBM-first discovery are **agent environment** concerns (skill + MCP), not text injected into every brief. The gate shows stack status and can Install / fix when helpers are available.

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
3. Pick a configured target from the selection box.
4. Leave **Scan project (CBM)** ON unless you want agent-context-only enrich (agent context is always scanned).
5. Click **Refine**.
6. Review the clarified brief in the output area.
7. Click **Confirm** to copy the final brief to the clipboard.
8. Paste it into your coding agent and send.

If the selection box is empty, the UI shows:

`Install Ollama or configure a cloud API`

---

## Cloud setup

Use the `Cloud Settings` button in the main UI to configure cloud-backed targets. The popup lets you enter:

- Cloud service name
- Model name
- Base URL
- API key environment variable
- API key

Only configured cloud services appear in the selection box. The tool does not add a generic or unspecific cloud entry.

If no Ollama model or cloud API is configured, the `Refine` button stays disabled.

---

## Run with a cloud target

### From the gate UI

Use the desktop gate if you want the full review flow.

- Enter the raw prompt.
- Choose the cloud target.
- Click **Refine**.
- Watch the progress bar and log updates.
- Use **Cancel refine** if the run is taking too long.

### From the script

Cloud streaming refine for the brief is handled by the gate UI. For CLI clarity against Ollama (local), use:

```powershell
python refine_prompt.py "your raw prompt here"
```

#### `--log` (text, not a path)

There is **no** `--log-file`. Pass the dump as a string. For a file, use `Get-Content -Raw`:

```powershell
python refine_prompt.py "fix the spawn bug" --log "NullReferenceException at HexGrid.cs:120"

python refine_prompt.py "fix the spawn bug" --log (Get-Content .\error.txt -Raw)
```

Optional: `python refine_prompt.py --status` (install guide only when something is MISSING); `--install-agent-stack`; enrich flags `--scan-cbm`, `--include-agent-context`, CLI-only `--agent-context "…"`.

Gate UI always scans agent context; **Scan project (CBM)** defaults ON; use **Error / Debug / Log** for dumps (→ LOG, not TASK). No agent-context paste box.

---

## What the output includes

The refined result is the clarified brief only (**TASK** = real ask; dumps under fenced **LOG**). It does **not** prepend Caveman or CBM directive text — install those in the agent environment (gate Install / fix or manual guide).
`REQUIREMENTS` and `CONSTRAINTS` must be explicit-only user statements. Unknown or missing details go to `OPEN_QUESTIONS`, not inferred requirements.

---

## Troubleshooting

- `Install Ollama or configure a cloud API`: no configured target is available.
- No response from the tool: make sure the configured service is reachable and the API key is set.
- Wrong model picked: update the model value in `.userconfig` or via Cloud Settings.
- Slow response: choose a smaller model or a provider with faster first-token latency.
- Agent stack MISSING in the gate: click Install / fix inside a HexaFleetGodot checkout, or Show install guide on a bare portable copy.

---

## Quick checklist

- Target configured
- `.userconfig` updated
- Cloud service visible in the selection box
- Refine button enabled
