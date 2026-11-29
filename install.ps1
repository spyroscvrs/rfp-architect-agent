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

    throw @"
Python 3 was not found.

Required before install.bat can succeed on Windows:
- Python 3.10 or newer
- either 'python' or 'py' available on PATH
- permission to create folders inside this toolkit directory
- internet access to download Python packages from PyPI

If your corporate laptop blocks Python installs or PyPI access, ask IT to pre-install Python 3.10+ with venv support.
You can also set PYTHON_BIN to a specific Python executable before running install.bat.
"@
}

function Invoke-PythonStep {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Description,
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments,
        [switch]$AllowFailure
    )

    Write-Host ""
    Write-Host ">> $Description"
    & $Python.Command @($Python.PrefixArgs + $Arguments)
    $exitCode = $LASTEXITCODE

    if ($exitCode -ne 0 -and -not $AllowFailure) {
        throw "Step failed: $Description (exit code $exitCode)"
    }

    return $exitCode
}

$Python = Get-PythonLaunchSpec
$VenvPython = Join-Path $RootDir '.venv\Scripts\python.exe'

Write-Host "Using Python launcher: $($Python.Command) $($Python.PrefixArgs -join ' ')"
Write-Host "Install location: $RootDir"

$versionOutput = & $Python.Command @($Python.PrefixArgs + @('-c', 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}")'))
if ($LASTEXITCODE -ne 0) {
    throw 'Could not query the Python version from the selected launcher.'
}
Write-Host "Python version: $versionOutput"

$venvExitCode = Invoke-PythonStep -Description 'Creating virtual environment with venv' -Arguments @('-m', 'venv', '.venv') -AllowFailure
if ($venvExitCode -ne 0 -or -not (Test-Path $VenvPython)) {
    Write-Host ''
    Write-Host 'Standard venv creation failed. Trying fallback via virtualenv...'
    Invoke-PythonStep -Description 'Bootstrapping pip with ensurepip' -Arguments @('-m', 'ensurepip', '--upgrade') -AllowFailure | Out-Null
    Invoke-PythonStep -Description 'Installing virtualenv fallback' -Arguments @('-m', 'pip', 'install', '--user', '--upgrade', 'pip', 'setuptools', 'wheel', 'virtualenv')
    Invoke-PythonStep -Description 'Creating virtual environment with virtualenv fallback' -Arguments @('-m', 'virtualenv', '.venv')
}

if (-not (Test-Path $VenvPython)) {
    throw @"
Failed to create the virtual environment in $RootDir\.venv

What must already be allowed on the workstation:
- Python 3.10+ installed locally
- Python venv support available
- permission to create files under this folder
- permission to install Python packages from PyPI

If this is a locked corporate laptop, ask IT to pre-approve those items.
"@
}

& $VenvPython -m pip install --upgrade pip setuptools wheel
if ($LASTEXITCODE -ne 0) {
    throw @"
Failed while upgrading pip, setuptools, and wheel inside the virtual environment.

Most common cause on corporate laptops: package download access is blocked.
Ask IT to allow PyPI access or provide an internal Python package mirror.
"@
}

& $VenvPython -m pip install -e .
if ($LASTEXITCODE -ne 0) {
    throw @"
Failed while installing RFP Architect into the virtual environment.

Check that this machine can reach PyPI and download the toolkit dependencies, including Docling.
"@
}

Write-Host ''
Write-Host 'Installation complete.'
Write-Host "Environment: $RootDir\.venv"
Write-Host ''
Write-Host 'Where to place client files:'
Write-Host '  <workspace>\inputs\raw'
Write-Host 'Optional analyst notes:'
Write-Host '  <workspace>\inputs\notes'
Write-Host ''
Write-Host 'Team workflow:'
Write-Host '  1. close this window'
Write-Host '  2. open this folder in VS Code'
Write-Host '  3. use the RFP Architect agent'
Write-Host '  4. ask it to run the doctor check'
Write-Host '  5. initialize a workspace and place client files into inputs\raw'
Write-Host ''
Write-Host 'If you want to test from terminal first:'
Write-Host '  .\.venv\Scripts\python.exe -m rfp_architect doctor'
Write-Host '  .\.venv\Scripts\python.exe -m rfp_architect init-workspace .\workspaces\acme-rfp'
Write-Host '  .\.venv\Scripts\python.exe -m rfp_architect analyze .\workspaces\acme-rfp --title "Acme RFP"'