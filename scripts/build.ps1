<#
  DEVELOPER BUILD SCRIPT - produces the installers for shops:
      dist\PyPOS-Setup-<version>.exe        Windows 10/11 (64-bit)
      dist\PyPOS-Setup-<version>-win7.exe   Windows 7 SP1 / 8 / 8.1 (32- and 64-bit)

  Steps: build React UI -> bundle Python with PyInstaller (PyPOS.exe + PyPOS-Service.exe)
         -> compile the Inno Setup installer. Steps 2-3 run once per target.

  Needs (on the build PC only):
    * win10 target: Python 3.11+ (64-bit)
    * win7 target:  Python 3.8 32-bit (the last Python that runs on Windows 7; 32-bit so the same
                    program runs on 32- and 64-bit Windows 7). Get "Windows installer (32-bit)" of 3.8.10 from
                    https://www.python.org/downloads/release/python-3810/ . Found with "py -3.8-32", or pass
                    -Python38 C:\path\to\python.exe (or set PYPOS_PY38).
    * Optional: Node.js 20+ (only if you changed the React code; otherwise the prebuilt UI is used).
    * Inno Setup 6 is installed automatically via winget if missing.

  Usage, from the project folder:
      powershell -ExecutionPolicy Bypass -File scripts\build.ps1                  # both installers
      powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Target win10    # only Windows 10/11
      powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Target win7     # only Windows 7
      powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -InstallerOnly   # reuse dist\PyPOS*, only redo step 3
#>
param(
  [ValidateSet("all", "win10", "win7")][string]$Target = "all",
  [switch]$InstallerOnly,
  [string]$Python38 = $env:PYPOS_PY38
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$version = (Select-String -Path backend\app\__init__.py -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
$targets = if ($Target -eq "all") { @("win10", "win7") } else { @($Target) }
Write-Host "Building PyPOS $version for: $($targets -join ', ')" -ForegroundColor Green

# Per-target settings
$cfg = @{
  win10 = @{ Venv = ".venv";      Req = "requirements-dev.txt";  Dist = "PyPOS";      Iss = @();         Setup = "PyPOS-Setup-$version.exe" }
  win7  = @{ Venv = ".venv-win7"; Req = "requirements-win7.txt"; Dist = "PyPOS-win7"; Iss = @("/DWin7"); Setup = "PyPOS-Setup-$version-win7.exe" }
}

function Get-PyVersion($py) {
  $exeArgs = $py.Args
  try { return (& $py.Exe @exeArgs -c "import sys, struct; print('%d.%d %d' % (sys.version_info[0], sys.version_info[1], struct.calcsize('P') * 8))" 2>$null) }
  catch { return $null }
}

# Returns @{Exe; Args} of a suitable base Python for the target, or throws with instructions.
function Find-Python([string]$t) {
  if ($t -eq "win7") {
    $cands = @()
    if ($Python38) { $cands += @{ Exe = $Python38; Args = @() } }
    if (Get-Command py -ErrorAction SilentlyContinue) { $cands += @{ Exe = "py"; Args = @("-3.8-32") } }
    foreach ($c in $cands) {
      if ((Get-PyVersion $c) -eq "3.8 32") { return $c }
    }
    throw "The Windows 7 build needs Python 3.8 32-bit. Install 'Windows installer (32-bit)' from https://www.python.org/downloads/release/python-3810/ (or pass -Python38 C:\path\to\python.exe), then run this script again. To build only the Windows 10 installer use -Target win10."
  }
  $cands = @()
  if (Get-Command py -ErrorAction SilentlyContinue) { $cands += @{ Exe = "py"; Args = @("-3") } }
  if (Get-Command python -ErrorAction SilentlyContinue) { $cands += @{ Exe = "python"; Args = @() } }
  foreach ($c in $cands) {
    $v = Get-PyVersion $c
    if ($v -and [version]($v.Split(" ")[0]) -ge [version]"3.11") { return $c }
  }
  throw "Python 3.11 or newer is required. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then open a NEW terminal and run this script again."
}

if ($InstallerOnly) {
  foreach ($t in $targets) {
    if (-not (Test-Path "dist\$($cfg[$t].Dist)\PyPOS-Service.exe")) { throw "dist\$($cfg[$t].Dist) not found - run the full build first (without -InstallerOnly)." }
  }
  Write-Host "Skipping steps 1-2, reusing the existing dist folders" -ForegroundColor Yellow
} else {
  # Check all Pythons up front, so a missing Python 3.8 is reported before a long build.
  $pythons = @{}
  foreach ($t in $targets) { $pythons[$t] = Find-Python $t }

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

  foreach ($t in $targets) {
    $c = $cfg[$t]; $py = $pythons[$t]
    Write-Host "`n==> 2/3 [$t] Bundling Python (PyInstaller) with Python $(Get-PyVersion $py)-bit" -ForegroundColor Cyan
    Push-Location backend
    $venvPy = "$($c.Venv)\Scripts\python.exe"
    if (-not (Test-Path $venvPy)) {
      $pyArgs = $py.Args
      & $py.Exe @pyArgs -m venv $c.Venv
      if ($LASTEXITCODE) { throw "Could not create the Python virtual environment $($c.Venv)" }
    }
    & $venvPy -m pip install --upgrade pip
    & $venvPy -m pip install -r $c.Req
    if ($LASTEXITCODE) { throw "pip install failed ($t)" }
    & $venvPy -m pytest -q -p no:cacheprovider
    if ($LASTEXITCODE) { throw "Tests failed ($t) - not building an installer" }
    if (Test-Path "..\dist\$($c.Dist)") { Remove-Item -Recurse -Force "..\dist\$($c.Dist)" }
    $env:PYPOS_DIST_NAME = $c.Dist
    & $venvPy -m PyInstaller --noconfirm --clean --distpath ..\dist --workpath "..\build\$t" pypos.spec
    $code = $LASTEXITCODE
    Remove-Item Env:\PYPOS_DIST_NAME
    if ($code) { throw "PyInstaller failed ($t)" }
    Pop-Location
  }
}

$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
  Write-Host "Inno Setup not found - installing it with winget..."
  winget install --id JRSoftware.InnoSetup -e --silent --accept-package-agreements --accept-source-agreements
  $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $iscc) { throw "Please install Inno Setup 6 from https://jrsoftware.org/isdl.php and run this script again." }
}
foreach ($t in $targets) {
  Write-Host "`n==> 3/3 [$t] Compiling the installer (Inno Setup)" -ForegroundColor Cyan
  $issArgs = $cfg[$t].Iss
  & $iscc "/DAppVersion=$version" @issArgs installer\PyPOS.iss
  if ($LASTEXITCODE) { throw "Installer compilation failed ($t)" }
}

Write-Host "`nDone!  Give the shop the file for its Windows version:" -ForegroundColor Green
foreach ($t in $targets) {
  $label = if ($t -eq "win7") { "Windows 7 / 8 / 8.1" } else { "Windows 10 / 11  " }
  Write-Host "   $label  $root\dist\$($cfg[$t].Setup)" -ForegroundColor Green
}
