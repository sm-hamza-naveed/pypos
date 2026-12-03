<#
  DEVELOPER BUILD SCRIPT - produces the single installer for shops:
      dist\PyPOS-Setup-<version>.exe

  Steps: build React UI -> bundle Python with PyInstaller (PyPOS.exe + PyPOS-Service.exe)
         -> compile the Inno Setup installer.
  Needs (on the build PC only): Python 3.11+. Optional: Node.js 20+ (only if you changed the React code;
  otherwise the prebuilt UI is used). Inno Setup 6 is installed automatically via winget if missing.

  Usage, from the project folder:
      powershell -ExecutionPolicy Bypass -File scripts\build.ps1
      powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -InstallerOnly   # reuse dist\PyPOS, only redo step 3
#>
param([switch]$InstallerOnly)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$version = (Select-String -Path backend\app\__init__.py -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "Building PyPOS $version" -ForegroundColor Green

if ($InstallerOnly) {
  if (-not (Test-Path dist\PyPOS\PyPOS-Service.exe)) { throw "dist\PyPOS not found - run the full build first (without -InstallerOnly)." }
  Write-Host "Skipping steps 1-2, reusing dist\PyPOS" -ForegroundColor Yellow
} else {
# ---------- pre-flight checks ----------
# Python: prefer the "py" launcher (always installed with python.org Python), else "python".
$pyExe = $null; $pyArgs = @(); $pyver = $null
if (Get-Command py -ErrorAction SilentlyContinue) { $pyExe = "py"; $pyArgs = @("-3") }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $pyExe = "python" }
if ($pyExe) {
  try { $pyver = & $pyExe @pyArgs -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null } catch { $pyver = $null }
  if (-not $pyver -or [version]$pyver -lt [version]"3.11") { $pyExe = $null }
}
if (-not $pyExe) {
  throw "Python 3.11 or newer is required. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then open a NEW terminal and run this script again."
}
Write-Host "Using Python $pyver"

Write-Host "`n==> 1/3 React UI" -ForegroundColor Cyan
if (Get-Command npm -ErrorAction SilentlyContinue) {
  Push-Location frontend
  npm ci
  if ($LASTEXITCODE) { npm install; if ($LASTEXITCODE) { throw "npm install failed" } }
  npm run build
  if ($LASTEXITCODE) { throw "Frontend build failed" }
  Pop-Location
  if (Test-Path backend\frontend_dist) { Remove-Item -Recurse -Force backend\frontend_dist }
  Copy-Item -Recurse frontend\dist backend\frontend_dist
} elseif (Test-Path backend\frontend_dist\index.html) {
  Write-Host "Node.js not found - using the prebuilt UI in backend\frontend_dist (fine unless you changed the React code)." -ForegroundColor Yellow
} else {
  throw "Node.js is needed to build the UI. Install the LTS version from https://nodejs.org, open a NEW terminal and run this script again."
}

Write-Host "`n==> 2/3 Bundling Python (PyInstaller)" -ForegroundColor Cyan
Push-Location backend
if (-not (Test-Path .venv\Scripts\python.exe)) {
  & $pyExe @pyArgs -m venv .venv
  if ($LASTEXITCODE) { throw "Could not create the Python virtual environment" }
}
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if ($LASTEXITCODE) { throw "pip install failed" }
.\.venv\Scripts\python.exe -m pytest -q
if ($LASTEXITCODE) { throw "Tests failed - not building an installer" }
if (Test-Path ..\dist\PyPOS) { Remove-Item -Recurse -Force ..\dist\PyPOS }
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --distpath ..\dist --workpath ..\build pypos.spec
if ($LASTEXITCODE) { throw "PyInstaller failed" }
Pop-Location

}

Write-Host "`n==> 3/3 Compiling the installer (Inno Setup)" -ForegroundColor Cyan
$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
  Write-Host "Inno Setup not found - installing it with winget..."
  winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
  $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $iscc) { throw "Please install Inno Setup 6 from https://jrsoftware.org/isdl.php and run this script again." }
}
& $iscc "/DAppVersion=$version" installer\PyPOS.iss
if ($LASTEXITCODE) { throw "Installer compilation failed" }

Write-Host "`nDone!  Give this single file to the shop:" -ForegroundColor Green
Write-Host "   $root\dist\PyPOS-Setup-$version.exe" -ForegroundColor Green
