param(
    [Parameter(Mandatory = $true)][string]$TranslationsJson,
    [Parameter(Mandatory = $true)][string]$BibJson,
    [Parameter(Mandatory = $true)][string]$OutputDir,
    [Parameter(Mandatory = $true)][string]$BaseName,
    [string]$DrawingsJson = "",
    [string]$SourceLanguage = "",
    [ValidateSet("auto", "zh_only", "bilingual")][string]$OutputMode = "auto",
    [bool]$IncludeDrawings = $true,
    [string]$EvidenceLabel = "",
    [string]$PythonPath = "",
    [string]$SkillDir = "",
    [string]$ExternalModelProvider = "none",
    [string]$ExternalModelScope = "none",
    [bool]$ExternalModelReviewed = $false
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
        & $candidate -c "import docx, PIL" *> $null
        if ($LASTEXITCODE -eq 0) { return $candidate }
    }
    throw "No usable Python interpreter with python-docx and Pillow found. Pass -PythonPath explicitly."
}

if ([string]::IsNullOrWhiteSpace($SkillDir)) {
    $SkillDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
}
$PythonPath = Resolve-PythonExe -ExplicitPath $PythonPath

$OutputDir = [System.IO.Path]::GetFullPath($OutputDir)
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$version = 1
do {
    $outputName = "{0}_v{1}.docx" -f $BaseName, $version
    $outputDocx = Join-Path $OutputDir $outputName
    if (-not (Test-Path -LiteralPath $outputDocx)) { break }
    $version++
} while ($true)

$processDir = Join-Path $OutputDir ("_过程文件\v{0}" -f $version)
New-Item -ItemType Directory -Force -Path $processDir | Out-Null
$template = Join-Path $SkillDir "assets\foreign_patent_translation_template.docx"
$builder = Join-Path $SkillDir "scripts\build_patent_translation.py"
$verifier = Join-Path $SkillDir "scripts\verify_output.py"

$arguments = @(
    $builder,
    "--template", $template,
    "--translations", ([System.IO.Path]::GetFullPath($TranslationsJson)),
    "--bibliography", ([System.IO.Path]::GetFullPath($BibJson)),
    "--output", $outputDocx,
    "--source-language", $SourceLanguage,
    "--output-mode", $OutputMode
)
if ($IncludeDrawings) { $arguments += "--include-drawings" } else { $arguments += "--no-include-drawings" }
if ($DrawingsJson) { $arguments += @("--drawings", ([System.IO.Path]::GetFullPath($DrawingsJson))) }
if ($EvidenceLabel) { $arguments += @("--evidence-label", $EvidenceLabel) }

& $PythonPath @arguments
if ($LASTEXITCODE -ne 0) { throw "Patent translation builder failed with exit code $LASTEXITCODE" }

$bib = Get-Content -LiteralPath $BibJson -Raw -Encoding UTF8 | ConvertFrom-Json
$rawClaimCount = $null
if ($bib.bibliographic_overrides -and $null -ne $bib.bibliographic_overrides.'权利要求数' -and [string]$bib.bibliographic_overrides.'权利要求数' -ne "") {
    $rawClaimCount = $bib.bibliographic_overrides.'权利要求数'
} elseif ($bib.fields -and $null -ne $bib.fields.'权利要求数') {
    $rawClaimCount = $bib.fields.'权利要求数'
} elseif ($null -ne $bib.'权利要求数') {
    $rawClaimCount = $bib.'权利要求数'
}
$expectedClaims = 0
if ($null -ne $rawClaimCount) { [void][int]::TryParse([string]$rawClaimCount, [ref]$expectedClaims) }

$expectedDrawings = 0
if ($IncludeDrawings -and $DrawingsJson) {
    $drawingPayload = Get-Content -LiteralPath $DrawingsJson -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($null -ne $drawingPayload.drawings) { $expectedDrawings = @($drawingPayload.drawings).Count } else { $expectedDrawings = @($drawingPayload).Count }
}
$reportPath = Join-Path $processDir ("verify_report_v{0}.json" -f $version)
$verifyArgs = @($verifier, $outputDocx, "--report", $reportPath)
if ($expectedClaims -gt 0) { $verifyArgs += @("--expected-claims", $expectedClaims) }
$verifyArgs += @("--expected-drawings", $expectedDrawings)
if ($expectedDrawings -gt 0) { $verifyArgs += "--require-drawings" }
& $PythonPath @verifyArgs
if ($LASTEXITCODE -ne 0) { throw "Patent translation verification failed with exit code $LASTEXITCODE" }

Copy-Item -LiteralPath $TranslationsJson -Destination (Join-Path $processDir "translations_input.json") -Force
Copy-Item -LiteralPath $BibJson -Destination (Join-Path $processDir "bibliography_input.json") -Force
if ($DrawingsJson) { Copy-Item -LiteralPath $DrawingsJson -Destination (Join-Path $processDir "drawings_input.json") -Force }

$manifest = [ordered]@{
    version = $version
    output = $outputDocx
    source_language = $SourceLanguage
    output_mode = $OutputMode
    include_drawings = $IncludeDrawings
    drawings_count = $expectedDrawings
    claims_count = $expectedClaims
    evidence_label = $EvidenceLabel
    external_model = [ordered]@{
        provider = $ExternalModelProvider
        scope = $ExternalModelScope
        reviewed = $ExternalModelReviewed
    }
    validation = [ordered]@{
        structural_report = $reportPath
        render_status = "pending_native_editor_review"
        render_note = "OOXML structural validation passed via verify_output.py; open in Word or WPS to confirm final pagination."
    }
}
$manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $processDir ("manifest_v{0}.json" -f $version)) -Encoding UTF8
Write-Output $outputDocx
