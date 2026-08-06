param([switch]$SkipConfig)

$ErrorActionPreference = "Stop"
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
if (-not $python) { throw "Python 3.10 or newer is required." }

$arguments = @(Join-Path $PSScriptRoot "setup_pc.py")
if ($SkipConfig) { $arguments += "--skip-config" }
& $python @pythonPrefix @arguments
exit $LASTEXITCODE