$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

$PythonBin = if ($env:PYTHON_BIN) { $env:PYTHON_BIN } else { 'python' }

& $PythonBin -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
& .\.venv\Scripts\python.exe -m pip install -e .

Write-Host ''
Write-Host 'Installation complete.'
Write-Host "Environment: $RootDir\.venv"
Write-Host ''
Write-Host 'Team workflow:'
Write-Host '  1. close this window'
Write-Host '  2. open this folder in VS Code'
Write-Host '  3. use the RFP Architect agent'
Write-Host '  4. ask it to run the doctor check'
Write-Host ''
Write-Host 'If you want to test from terminal first:'
Write-Host '  .\.venv\Scripts\python.exe -m rfp_architect doctor'
