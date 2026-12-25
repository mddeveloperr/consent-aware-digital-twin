# Start the backend, using ./venv if it exists
$root = Split-Path -Parent $PSScriptRoot
$activate = Join-Path $root "venv\Scripts\Activate.ps1"
if (Test-Path $activate) { & $activate }
$env:PYTHONIOENCODING = "utf-8"
Set-Location $PSScriptRoot
python app.py
