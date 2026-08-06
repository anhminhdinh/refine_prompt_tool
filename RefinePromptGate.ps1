# RefinePromptGate.ps1 - Windows launcher for the cross-platform prompt gate.
# Usage (from this repository root or anywhere):
#   .\RefinePromptGate.ps1
#   .\RefinePromptGate.ps1 -Model "qwen3-coder:30b"
#   .\RefinePromptGate.ps1 -Backend cloud
# Linux/macOS: bash ./RefinePromptGate.sh
# macOS double-click: ./RefinePromptGate.command

[CmdletBinding()]
param(
    [string]$Model = "",
    [ValidateSet("auto", "cloud", "ollama", "none")]
    [string]$Backend = "auto",
    [switch]$SkipLlm,
    [string]$Raw = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Gate = Join-Path $ScriptDir "refine_prompt_gate.py"

if (-not (Test-Path $Gate)) {
    Write-Error "Missing $Gate"
    exit 1
}

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    $py = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $py) {
    Write-Error "python not found on PATH"
    exit 1
}

$argsList = @($Gate)
if ($Model) { $argsList += @("--model", $Model) }
if ($SkipLlm) {
    $argsList += @("--backend", "none")
} elseif ($Backend) {
    $argsList += @("--backend", $Backend)
}
if ($Raw) { $argsList += @("--raw", $Raw) }

& $py.Source @argsList
exit $LASTEXITCODE
