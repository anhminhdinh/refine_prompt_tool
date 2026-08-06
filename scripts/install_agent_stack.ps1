param(
    [switch]$ForceSkills,
    [switch]$SkipSkills,
    [switch]$SkipCbm,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$installer = Join-Path $PSScriptRoot "install_agent_stack.py"
$python = $null
$pythonPrefix = @()
foreach ($candidate in @(
    @{ Name = "python"; Prefix = @() },
    @{ Name = "python3"; Prefix = @() },
    @{ Name = "py"; Prefix = @("-3") }
)) {
    if (-not (Get-Command $candidate.Name -ErrorAction SilentlyContinue)) { continue }
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $candidate.Name @($candidate.Prefix) -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" *> $null
    $valid = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $previousPreference
    if ($valid) {
        $python = $candidate.Name
        $pythonPrefix = @($candidate.Prefix)
        break
    }
}
if (-not $python) {
    throw "Python 3.10 or newer is required. Install it, then run this script again."
}

$arguments = @($installer)
if ($ForceSkills) { $arguments += "--force-skills" }
if ($SkipSkills) { $arguments += "--skip-skills" }
if ($SkipCbm) { $arguments += "--skip-cbm" }
if ($DryRun) { $arguments += "--dry-run" }

& $python @pythonPrefix @arguments
exit $LASTEXITCODE