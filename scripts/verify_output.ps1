param(
    [Parameter(Mandatory = $true)][string]$DocxPath,
    [int]$ExpectedClaims = 0,
    [int]$ExpectedDrawings = -1,
    [switch]$RequireDrawings,
    [string]$ReportPath = "",
    [string]$PythonPath = "",
    [string]$SkillDir = ""
)
$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($SkillDir)) {
    $SkillDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
}
if ([string]::IsNullOrWhiteSpace($PythonPath)) {
    if ($env:CODEX_BUNDLED_PYTHON -and (Test-Path -LiteralPath $env:CODEX_BUNDLED_PYTHON)) {
        $PythonPath = $env:CODEX_BUNDLED_PYTHON
    } else {
        $command = Get-Command python -ErrorAction SilentlyContinue
        if (-not $command) { throw "Python not found. Pass -PythonPath from load_workspace_dependencies." }
        $PythonPath = $command.Source
    }
}
$script = Join-Path $SkillDir "scripts\verify_output.py"
$arguments = @($script, ([System.IO.Path]::GetFullPath($DocxPath)))
if ($ExpectedClaims -gt 0) { $arguments += @("--expected-claims", $ExpectedClaims) }
if ($ExpectedDrawings -ge 0) { $arguments += @("--expected-drawings", $ExpectedDrawings) }
if ($RequireDrawings) { $arguments += "--require-drawings" }
if ($ReportPath) { $arguments += @("--report", ([System.IO.Path]::GetFullPath($ReportPath))) }
& $PythonPath @arguments
exit $LASTEXITCODE
