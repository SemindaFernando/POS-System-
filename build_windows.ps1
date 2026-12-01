$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

python -m pip install -r requirements-build.txt
python -m PyInstaller --noconfirm --clean "POS-System.spec"

$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if (-not $compiler) {
    throw "Install Inno Setup 6 and ensure ISCC.exe is on PATH before building the installer."
}
& $compiler.Source "installer.iss"
