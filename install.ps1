$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

function Get-PythonLaunchSpec {
    if ($env:PYTHON_BIN) {
        return [pscustomobject]@{ Command = $env:PYTHON_BIN; PrefixArgs = @() }
    }

    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCmd) {
        return [pscustomobject]@{ Command = $pythonCmd.Source; PrefixArgs = @() }
    }

    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCmd) {
        return [pscustomobject]@{ Command = $pyCmd.Source; PrefixArgs = @('-3') }
    }

    throw "Python 3 was not found. Install Python 3 and make sure either 'python' or 'py' is available on PATH, or set the PYTHON_BIN environment variable first."
}

$Python = Get-PythonLaunchSpec
$VenvPython = Join-Path $RootDir '.venv\Scripts\python.exe'

Write-Host "Using Python launcher: $($Python.Command) $($Python.PrefixArgs -join ' ')"

& $Python.Command @($Python.PrefixArgs + @('-m', 'venv', '.venv'))
if ($LASTEXITCODE -ne 0) {
    throw "Failed to create the virtual environment in $RootDir\.venv"
}

if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment was created incorrectly. Expected Python executable not found at $VenvPython"
}

& $VenvPython -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) {
    throw 'Failed while upgrading pip, setuptools, and wheel inside the virtual environment.'
}

& $VenvPython -m pip install -e .
if ($LASTEXITCODE -ne 0) {
    throw 'Failed while installing RFP Architect into the virtual environment.'
}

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