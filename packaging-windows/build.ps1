$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$root = 'E:\PracaMagisterska'
if (-not (Test-Path -LiteralPath $root)) { throw 'E data drive unavailable' }
New-Item -ItemType Directory -Force -Path "$root\temp","$root\build","$root\releases" | Out-Null
$env:TEMP = $env:TMP = $env:TMPDIR = "$root\temp"
$env:MPLCONFIGDIR = "$root\temp\afs-mpl"
$env:UV_CACHE_DIR = "$root\temp\uv"
$env:UV_PROJECT_ENVIRONMENT = "$root\build\afs-env"
$env:PYINSTALLER_CONFIG_DIR = "$root\temp\pyinstaller"
uv sync --locked --extra gui --group build --no-editable --reinstall-package astronomical-frame-selection
if ($LASTEXITCODE) { throw 'Build environment failed' }
& "$root\build\afs-env\Scripts\python.exe" packaging-windows/build.py
if ($LASTEXITCODE) { throw 'Build or self-check failed' }
