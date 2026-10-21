# Windows PowerShell 完整门禁入口；目标项目语言不限。
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$runtime = $null
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 -c "import sys" 2>$null
    if ($LASTEXITCODE -eq 0) { $runtime = @("py", "-3") }
}
if (-not $runtime -and (Get-Command python3 -ErrorAction SilentlyContinue)) {
    & python3 -c "import sys" 2>$null
    if ($LASTEXITCODE -eq 0) { $runtime = @("python3") }
}
if (-not $runtime -and (Get-Command python -ErrorAction SilentlyContinue)) {
    & python -c "import sys" 2>$null
    if ($LASTEXITCODE -eq 0) { $runtime = @("python") }
}
if (-not $runtime) {
    throw "H001: Harness 需要 Python 3 标准库运行时；目标项目本身可以使用任意语言。"
}

if ($runtime.Count -eq 2) {
    & $runtime[0] $runtime[1] scripts/harness.py check
} else {
    & $runtime[0] scripts/harness.py check
}
exit $LASTEXITCODE
