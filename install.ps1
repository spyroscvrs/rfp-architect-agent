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
- internet access to download Python packages
- permission to create folders inside this toolkit directory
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
$RequirementsFile = Join-Path $RootDir 'requirements-runtime.txt'

Write-Host "Using Python launcher: $($Python.Command) $($Python.PrefixArgs -join ' ')"
Write-Host "Install location: $RootDir"
Write-Host 'Runtime dependency profile: docling only'

$versionOutput = & $Python.Command @($Python.PrefixArgs + @('-c', 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}")'))
if ($LASTEXITCODE -ne 0) {
    throw 'Could not query the Python version from the selected launcher.'
}
Write-Host "Python version: $versionOutput"

$venvExitCode = Invoke-PythonStep -Description 'Creating virtual environment with venv' -Arguments @('-m', 'venv', '.venv') -AllowFailure
if ($venvExitCode -ne 0 -or -not (Test-Path $VenvPython)) {
    throw @"
Failed to create the virtual environment in $RootDir\.venv

This workstation must allow:
- Python 3.10+
- virtual environment creation
- writing files inside this toolkit folder
"@
}

& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw @"
Failed while upgrading pip inside the virtual environment.

Most common cause on corporate laptops: package download access is blocked.
"@
}

& $VenvPython -m pip install -r $RequirementsFile
if ($LASTEXITCODE -ne 0) {
    throw @"
Failed while installing the runtime dependency set.

This toolkit keeps runtime dependencies minimal, but it still needs:
- access to download Python packages
- permission to install Docling into the local virtual environment
"@
}

Write-Host ''
Write-Host 'Installation complete.'
Write-Host "Environment: $RootDir\.venv"
Write-Host ''
Write-Host 'What team members need in advance:'
Write-Host '  - Python 3.10+'
Write-Host '  - python or py on PATH'
Write-Host '  - internet access for Python package download'
Write-Host '  - VS Code and the chosen chat extension'
Write-Host ''
Write-Host 'Where to place client files:'
Write-Host '  workspaces\<client>\inputs\raw'
Write-Host 'Optional analyst notes:'
Write-Host '  workspaces\<client>\inputs\notes'
Write-Host ''
Write-Host 'Run commands with:'
Write-Host '  .\rfp-architect.bat doctor'
Write-Host '  .\rfp-architect.bat init-workspace .\workspaces\acme-rfp'
Write-Host '  .\rfp-architect.bat analyze .\workspaces\acme-rfp --title "Acme RFP"'