param(
    [switch]$AgentStackOnly,
    [switch]$ForceSkills,
    [switch]$SkipSkills,
    [switch]$SkipCbm,
    [switch]$DryRun
)

if (-not $AgentStackOnly) {
    Write-Warning "This packaged compatibility helper installs the agent stack only."
}
& (Join-Path $PSScriptRoot "install_agent_stack.ps1") `
    -ForceSkills:$ForceSkills -SkipSkills:$SkipSkills -SkipCbm:$SkipCbm -DryRun:$DryRun
exit $LASTEXITCODE
