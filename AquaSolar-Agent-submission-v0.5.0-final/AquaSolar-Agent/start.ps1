$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$environmentPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $environmentPython)) {
    $bundledPython = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
    if (-not (Test-Path -LiteralPath $bundledPython)) {
        $command = Get-Command python -ErrorAction SilentlyContinue
        if (-not $command) { throw 'Python 3.12 is required. Install Python, then run this launcher again.' }
        $bundledPython = $command.Source
    }
    Write-Host 'Preparing the local AquaSolar environment...'
    & $bundledPython -m venv (Join-Path $PSScriptRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
}
& $environmentPython -c 'import pvlib, pyproj, shapely, pandas, scipy'
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing project dependencies...'
    $wheelFolder = Join-Path $PSScriptRoot 'wheels'
    if (Test-Path -LiteralPath $wheelFolder) {
        & $environmentPython -u -m pip --isolated install --use-deprecated=legacy-certs --no-compile --no-index --find-links $wheelFolder -r (Join-Path $PSScriptRoot 'requirements-lock.txt')
    } else {
        & $environmentPython -u -m pip --isolated install --use-deprecated=legacy-certs --no-compile --disable-pip-version-check -r (Join-Path $PSScriptRoot 'requirements.txt')
    }
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. See README.md.' }
}
& $environmentPython -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('webview') else 1)"
if ($LASTEXITCODE -ne 0) {
    # No desktop-window library (a fresh computer): open the same app in the default browser instead.
    Write-Host 'Opening AquaSolar in your web browser. Keep this window open; press Ctrl+C to stop.'
    & $environmentPython -X utf8 (Join-Path $PSScriptRoot 'app.py') --open
    exit $LASTEXITCODE
}
& $environmentPython -X utf8 (Join-Path $PSScriptRoot 'desktop.py')
