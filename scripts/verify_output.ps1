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

function Resolve-PythonExe {
    param([string]$ExplicitPath)
    $candidates = @()
    if (-not [string]::IsNullOrWhiteSpace($ExplicitPath)) { $candidates += $ExplicitPath }
    if ($env:PYTHON_PATH) { $candidates += $env:PYTHON_PATH }
    if ($env:LOCALAPPDATA) {
        $pyRoot = Join-Path $env:LOCALAPPDATA "Programs\Python"
        if (Test-Path -LiteralPath $pyRoot) {
            $dirs = Get-ChildItem -LiteralPath $pyRoot -Directory -Filter "Python*" -ErrorAction SilentlyContinue | Sort-Object Name -Descending
            foreach ($dir in $dirs) {
                $candidates += (Join-Path $dir.FullName "python.exe")
            }
        }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -and ($cmd.Source -notmatch "WindowsApps")) {
        $candidates += $cmd.Source
    }
    foreach ($candidate in $candidates) {
        if (-not $candidate -or ($candidate -match "WindowsApps")) { continue }
        if (-not (Test-Path -LiteralPath $candidate)) { continue }
        & $candidate -c "import docx" *> $null
        if ($LASTEXITCODE -eq 0) { return $candidate }
    }
    throw "No usable Python interpreter with python-docx found. Pass -PythonPath explicitly."
}

if ([string]::IsNullOrWhiteSpace($SkillDir)) {
    $SkillDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
}
$PythonPath = Resolve-PythonExe -ExplicitPath $PythonPath

$script = Join-Path $SkillDir "scripts\verify_output.py"
$arguments = @($script, ([System.IO.Path]::GetFullPath($DocxPath)))
if ($ExpectedClaims -gt 0) { $arguments += @("--expected-claims", $ExpectedClaims) }
if ($ExpectedDrawings -ge 0) { $arguments += @("--expected-drawings", $ExpectedDrawings) }
if ($RequireDrawings) { $arguments += "--require-drawings" }
if ($ReportPath) { $arguments += @("--report", ([System.IO.Path]::GetFullPath($ReportPath))) }
& $PythonPath @arguments
exit $LASTEXITCODE
